"""Download the original dataset; see its license before redistribution."""
from pathlib import Path
from urllib.request import urlretrieve

URL = "https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset/resolve/main/Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"
path = Path(__file__).resolve().parents[1] / "data" / "bitext.csv"
if __name__ == "__main__":
    temp = path.with_suffix(".part")
    print("Downloading Bitext dataset...")
    try:
        urlretrieve(URL, temp)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    print(path)
