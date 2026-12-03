# preprocess.py
import os
import pandas as pd

def load_symptom_data(path=None):
    """
    Load the symptoms dataset.
    Returns a DataFrame with columns: ['all_symptoms', 'Disease']
    """
    if path is None:
        # Updated CSV file name
        path = os.path.join(os.path.dirname(__file__), "data", "DiseaseAndSymptoms.csv")
    
    if not os.path.exists(path):
        raise FileNotFoundError(f"Symptom CSV file not found: {path}")
    
    df = pd.read_csv(path)
    
    # Normalize text
    df = df.applymap(lambda x: str(x).strip().lower() if isinstance(x, str) else x)
    
    # Combine all symptom columns into a single string
    symptom_cols = df.columns.drop("Disease")
    df["all_symptoms"] = df[symptom_cols].apply(lambda row: " ".join(row.dropna().astype(str)), axis=1)
    
    return df[["all_symptoms", "Disease"]]


def load_precaution_data(path=None):
    """
    Load the precautions dataset.
    Returns a dictionary: {Disease: {Description, Precaution1, Precaution2, ...}}
    """
    if path is None:
        # Updated CSV file name
        path = os.path.join(os.path.dirname(__file__), "data", "Disease_Precautions.csv")
    
    if not os.path.exists(path):
        raise FileNotFoundError(f"Precautions CSV file not found: {path}")
    
    df = pd.read_csv(path)
    
    # Normalize text
    df = df.applymap(lambda x: str(x).strip().capitalize() if isinstance(x, str) else x)
    
    return df.set_index("Disease").to_dict(orient="index")


if __name__ == "__main__":
    # Quick test to verify CSVs load properly
    try:
        df_symptoms = load_symptom_data()
        print("✅ Symptoms CSV loaded successfully")
        print(df_symptoms.head())
    except Exception as e:
        print("❌ Error loading symptoms CSV:", e)
    
    try:
        precautions = load_precaution_data()
        print("✅ Precautions CSV loaded successfully")
        print(list(precautions.items())[:3])  # show first 3 entries
    except Exception as e:
        print("❌ Error loading precautions CSV:", e)
