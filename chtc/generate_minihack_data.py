"""
Generate MiniHack placeholder parquet for Verlog PPO (columns: prompt, id).

The trainer loads these files for batching; environment rollouts use envs.task.

Run locally (needs: pip install pandas pyarrow):

    python generate_minihack_data.py

Package for CHTC — paths must unpack to minihack/ under $HOME in the job:

    cd ~
    tar -czvf data.tar.gz minihack/
    scp data.tar.gz ${CHTC_USER}@ap2001.chtc.wisc.edu:/home/${CHTC_USER}/
"""
import os

import pandas as pd

SAVE_DIR = os.path.expanduser("~/minihack")
os.makedirs(SAVE_DIR, exist_ok=True)

TASK = "MiniHack-Corridor-R2-v0"


def generate_dataset(num_samples: int, output_filename: str) -> None:
    print(f"Generating {num_samples} placeholder rows for {TASK}...")
    data = []
    for i in range(num_samples):
        data.append(
            {
                "prompt": [
                    {
                        "role": "user",
                        "content": (
                            f"You are an agent in MiniHack ({TASK}). "
                            f"Episode {i}. What is your first action?"
                        ),
                    }
                ],
                "id": f"minihack_{TASK}_{i}",
            }
        )

    df = pd.DataFrame(data)
    save_path = os.path.join(SAVE_DIR, output_filename)
    df.to_parquet(save_path)
    print(f"Saved {len(df)} samples -> {save_path}")


if __name__ == "__main__":
    generate_dataset(10000, "train.parquet")
    generate_dataset(500, "test.parquet")
    print("\nDone. Package for CHTC:")
    print("  cd ~")
    print("  tar -czvf data.tar.gz minihack/")
