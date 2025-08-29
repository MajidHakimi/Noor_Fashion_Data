# test_reader.py
import pandas as pd
import os

# Define the path to the problematic file relative to the script location
try:
    BASE_PATH = os.path.dirname(__file__)
except NameError:
    BASE_PATH = os.getcwd()

file_to_test = os.path.join(BASE_PATH, 'configs', 'data', 'overheads.csv')

print("-" * 50)
print(f"Starting diagnostic test for pandas CSV reading.")
print(f"Pandas version being used: {pd.__version__}")
print(f"Attempting to read file: {file_to_test}")
print("-" * 50)

# Test 1: Try with the default 'C' engine
try:
    print("\n--> TEST 1: Attempting to read with the default 'C' engine...")
    df_c = pd.read_csv(file_to_test)
    print("    [SUCCESS] The file was read successfully with the 'C' engine.")
except Exception as e:
    print(f"    [FAILURE] The 'C' engine failed. Error: {e}")

# Test 2: Try with the more robust 'python' engine
try:
    print("\n--> TEST 2: Attempting to read with the 'python' engine...")
    df_py = pd.read_csv(file_to_test, engine='python')
    print("    [SUCCESS] The file was read successfully with the 'python' engine.")
except Exception as e:
    print(f"    [FAILURE] The 'python' engine failed. Error: {e}")

print("\n" + "-" * 50)
print("Diagnostic test finished.")
print("-" * 50)