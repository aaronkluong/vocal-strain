from pipeline.register import register_raw_audio


if __name__ == "__main__":
    count = register_raw_audio()
    print(f"Ingested {count} new audio file(s).")
