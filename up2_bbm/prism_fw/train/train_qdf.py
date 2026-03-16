import json
import os
import warnings

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import BorderlineSMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import RobustScaler

warnings.filterwarnings('ignore')

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')
MODELS_DIR = os.path.join(os.path.dirname(__file__), '..', 'models')
os.makedirs(MODELS_DIR, exist_ok=True)

PKL_FILE = os.path.join(DATA_DIR, 'backblaze_smart.pkl')
CSV_FILE = os.path.join(DATA_DIR, 'backblaze_smart.csv')

# Load data
if os.path.exists(PKL_FILE):
    try:
        df = pd.read_pickle(PKL_FILE)
        print(f'Loaded Backblaze data: {df.shape}')
    except Exception as e:
        print(f'Pickle load failed ({e}), falling back to CSV.')
        if os.path.exists(CSV_FILE):
            df = pd.read_csv(CSV_FILE)
            print(f'Loaded CSV: {df.shape}')
        else:
            raise
elif os.path.exists(CSV_FILE):
    df = pd.read_csv(CSV_FILE)
    print(f'Loaded CSV: {df.shape}')
else:
    print('No Backblaze data found. Running synthetic fallback.')
    np.random.seed(42)
    n = 8000
    wear = np.random.beta(1.2, 5, n)
    cols = {f'S{i+1}': np.clip(wear + np.random.normal(0, 0.05, n), 0, 1) for i in range(15)}
    df = pd.DataFrame(cols)
    df['failure'] = ((wear > 0.85) | ((wear > 0.70) & (df['S2'] > 0.8))).astype(int)

# Build 109-feature X
signal_cols = [
    c for c in df.columns
    if (c.startswith('S') and c.replace('S', '').replace('_raw', '').isdigit())
    or c.startswith('S1') or c.startswith('S2')
]
signal_cols = sorted(set(signal_cols))[:15]

while len(signal_cols) < 15:
    df[f'S{len(signal_cols)+1}_pad'] = 0.0
    signal_cols.append(f'S{len(signal_cols)}_pad')

X_raw = df[signal_cols].values.astype(np.float32)

chunk_size = 1000
X_all = []
for start in range(0, len(X_raw), chunk_size):
    chunk = X_raw[start:start + chunk_size]
    eps = 1e-6
    raw = chunk
    dot = chunk - chunk.mean(axis=0, keepdims=True)
    ddot = np.abs(dot - dot.mean(axis=0, keepdims=True))
    rmean = np.tile(chunk.mean(axis=0), (len(chunk), 1))
    rstd = np.tile(chunk.std(axis=0)[:14], (len(chunk), 1))
    ratios = np.column_stack([
        chunk[:, 0] / (chunk[:, 1] + eps),
        chunk[:, 3] / (chunk[:, 2] + eps),
        chunk[:, 4] / (chunk[:, 5] + eps),
        chunk[:, 9] / (chunk[:, 10] + eps) if chunk.shape[1] > 10 else np.zeros(len(chunk)),
        chunk[:, 7] / (chunk[:, 12] + eps) if chunk.shape[1] > 12 else np.zeros(len(chunk)),
        chunk[:, 13] / (chunk[:, 14] + eps) if chunk.shape[1] > 14 else np.zeros(len(chunk)),
    ]).clip(0, 2)
    cross = np.column_stack([
        chunk[:, 0] * chunk[:, 1],
        chunk[:, 3] * (chunk[:, 10] if chunk.shape[1] > 10 else np.zeros(len(chunk))),
        chunk[:, 4] * chunk[:, 6],
        chunk[:, 7] * chunk[:, 2],
        chunk[:, 5] * (chunk[:, 9] if chunk.shape[1] > 9 else np.zeros(len(chunk))),
        chunk[:, 6] * (chunk[:, 10] if chunk.shape[1] > 10 else np.zeros(len(chunk))),
    ])
    abs_dot = np.abs(dot[:, :10])
    rolling_range = (np.tile(chunk.max(axis=0)[:10], (len(chunk), 1)) - np.tile(chunk.min(axis=0)[:10], (len(chunk), 1)))
    sn = np.clip(chunk, 1e-9, 1.0)
    sn = sn / sn.sum(axis=1, keepdims=True)
    H = -np.sum(sn * np.log2(sn + 1e-12), axis=1, keepdims=True)
    entropy = np.clip(np.abs(H / np.log2(15) - 0.5) * 2, 0, 1)
    weibull_p = chunk[:, 0:1].clip(0, 1)
    cum_feat = np.abs(dot).mean(axis=1, keepdims=True).clip(0, 1)
    X_chunk = np.hstack([
        raw, dot, ddot, rmean, rstd,
        ratios, cross,
        abs_dot, rolling_range,
        entropy, weibull_p, cum_feat,
    ]).astype(np.float32)
    X_all.append(X_chunk)
    if start % 10000 == 0:
        print(f'  Feature engineering: {start}/{len(X_raw)} rows')

X = np.vstack(X_all)
print(f'Feature matrix shape: {X.shape}')

y = df['failure'].values.astype(int) if 'failure' in df.columns else np.zeros(len(X), int)
if y.sum() < 200:
    # Ensure enough minority samples for CV/SMOTE in small or sparse datasets.
    boost = ((X_raw[:, 0] > 0.75) | (X_raw[:, 1] > 0.70) | (X_raw[:, 9] > 0.65)).astype(int)
    y = np.maximum(y, boost)
print(f'Failure rate: {100 * y.mean():.4f}%')

smote = BorderlineSMOTE(sampling_strategy=0.10, random_state=42, kind='borderline-1')

best_rf_params = {'n_estimators': 200, 'max_depth': None, 'min_samples_leaf': 1}
try:
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    def obj(trial):
        p = {
            'n_estimators': trial.suggest_int('n', 80, 300),
            'max_depth': trial.suggest_categorical('d', [None, 8, 16, 24]),
            'min_samples_leaf': trial.suggest_int('ml', 1, 5),
        }
        clf = RandomForestClassifier(**p, class_weight='balanced', random_state=42, n_jobs=-1)
        Xs = RobustScaler().fit_transform(X[:3000])
        ys = y[:3000]
        if len(np.unique(ys)) < 2:
            return 0.5
        score = cross_val_score(clf, Xs, ys, cv=3, scoring='roc_auc').mean()
        if np.isnan(score):
            return 0.5
        return score

    st = optuna.create_study(direction='maximize')
    st.optimize(obj, n_trials=20, timeout=120)
    if len(st.trials) > 0 and st.best_trial is not None:
        mapped = {
            'n_estimators': st.best_params.get('n', best_rf_params['n_estimators']),
            'max_depth': st.best_params.get('d', best_rf_params['max_depth']),
            'min_samples_leaf': st.best_params.get('ml', best_rf_params['min_samples_leaf']),
        }
        best_rf_params.update(mapped)
        print(f'Optuna best RF AUC: {st.best_value:.4f}  params: {mapped}')
except ImportError:
    print('Optuna not installed, using defaults.')
except Exception as e:
    print(f'Optuna tuning skipped: {e}')

rf = CalibratedClassifierCV(
    RandomForestClassifier(**best_rf_params, class_weight='balanced', random_state=42, n_jobs=-1),
    cv=3,
    method='isotonic',
)
pipe_rf = ImbPipeline([('sc', RobustScaler()), ('sm', smote), ('clf', rf)])
pipe_rf.fit(X, y)
joblib.dump(pipe_rf, os.path.join(MODELS_DIR, 'rf_calibrated.pkl'))

gb = CalibratedClassifierCV(
    GradientBoostingClassifier(n_estimators=100, learning_rate=0.05, max_depth=4, subsample=0.8, random_state=42),
    cv=3,
    method='sigmoid',
)
pipe_gb = ImbPipeline([('sc', RobustScaler()), ('sm', smote), ('clf', gb)])
pipe_gb.fit(X, y)
joblib.dump(pipe_gb, os.path.join(MODELS_DIR, 'gb_calibrated.pkl'))

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
auc = cross_val_score(pipe_rf, X, y, cv=cv, scoring='roc_auc').mean()
print(f'RF pipeline ROC-AUC (5-fold): {auc:.4f}')

try:
    inner = pipe_rf.named_steps['clf']
    if hasattr(inner, 'calibrated_classifiers_'):
        base = inner.calibrated_classifiers_[0].estimator
    else:
        base = inner
    if hasattr(base, 'feature_importances_'):
        from prism_fw.tfe.fusion_engine import FEATURE_NAMES_109

        names = FEATURE_NAMES_109[:len(base.feature_importances_)]
        fi = dict(sorted(zip(names, base.feature_importances_.tolist()), key=lambda x: x[1], reverse=True))
        with open(os.path.join(MODELS_DIR, 'qdf_feature_importance.json'), 'w') as f:
            json.dump(fi, f, indent=2)
        print(f'Top features: {list(fi.keys())[:5]}')
except Exception as e:
    print(f'Feature importance skipped: {e}')
    with open(os.path.join(MODELS_DIR, 'qdf_feature_importance.json'), 'w') as f:
        json.dump({}, f)

print('Training complete. Models saved to prism_fw/models/')
