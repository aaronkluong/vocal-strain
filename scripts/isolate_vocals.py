from pipeline.isolate import isolate_with_demucs


if __name__ == "__main__":
    count = isolate_with_demucs()
    print(f"Created {count} isolated vocal file(s).")
