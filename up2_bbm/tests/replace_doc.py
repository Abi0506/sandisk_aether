import os

path = r'c:\Sandisk\up2_bbm\TECHNICAL_DOCUMENTATION.md'
with open(path, 'r', encoding='utf-8') as f:
    text = f.read()

# Fix Line 33
text = text.replace('- **Machine learning prediction** (SVM + SVR)', '- **Machine learning prediction** (Optuna RF + GB)')

# Fix Line 2074
text = text.replace('├─ RHB    ├─ AMPE   └─ SVR (regressor)', '├─ RHB    ├─ AMPE   └─ GB (Optuna)')

# Fix Line 2100
text = text.replace('│ ML (SVM)       │       │ └─ Flash Layer   │', '│ ML (RF/GB)     │       │ └─ Flash Layer   │')

# General cleanup
text = text.replace('explanations for Weibull, SVM, AMPE', 'explanations for Weibull, IFAD, AMPE')
text = text.replace('SVM/SVR', 'RF/GB')

with open(path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Final stray SVM/SVR references replaced.")
