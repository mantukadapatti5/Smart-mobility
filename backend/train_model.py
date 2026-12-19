"""Creates the synthetic dataset, trains and tests all algorithms and saves the best one. Usage: python train_model.py [rows]"""
import sys
from ml import engine
engine.train(int(sys.argv[1]) if len(sys.argv) > 1 else 30000)
print(engine.summary())
for m in engine.META["models"]: print(m)
print("simple estimates (MAE, min):", engine.META["baselines"])
