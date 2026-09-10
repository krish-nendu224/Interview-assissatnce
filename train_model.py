# # train_model.py
# import torch
# import pandas as pd
# import librosa
# from datasets import Dataset
# from transformers import (
#     WhisperProcessor, 
#     WhisperForConditionalGeneration, 
#     Seq2SeqTrainingArguments, 
#     Seq2SeqTrainer
# )

# print("1. Loading dataset from metadata.csv...")
# df = pd.read_csv("dataset/metadata.csv")
# dataset = Dataset.from_pandas(df)

# print("2. Downloading base model structure...")
# MODEL_ID = "openai/whisper-tiny"
# processor = WhisperProcessor.from_pretrained(MODEL_ID)
# model = WhisperForConditionalGeneration.from_pretrained(MODEL_ID)

# print("3. Converting audio waves into feature tensors...")
# def prepare_data(batch):
#     audio_path = batch["file_name"]
#     speech_array, sampling_rate = librosa.load(audio_path, sr=16000)
    
#     batch["input_features"] = processor.feature_extractor(
#         speech_array, sampling_rate=sampling_rate
#     ).input_features[0]
    
#     batch["labels"] = processor.tokenizer(batch["transcription"]).input_ids
#     return batch

# dataset = dataset.map(prepare_data, remove_columns=dataset.column_names)

# print("4. Setting training parameters...")
# training_args = Seq2SeqTrainingArguments(
#     output_dir="./my_trained_stt_model",
#     per_device_train_batch_size=1,
#     learning_rate=1e-5,
#     warmup_steps=2,
#     max_steps=10,
#     logging_steps=2,
#     save_steps=5,
#     eval_strategy="no",
#     fp16=False,
# )

# trainer = Seq2SeqTrainer(
#     model=model,
#     args=training_args,
#     train_dataset=dataset,
#     processing_class=processor.feature_extractor,
# )

# print("5. Starting training loop...")
# trainer.train()

# print("6. Saving trained model weights...")
# model.save_pretrained("./my_trained_stt_model")
# processor.save_pretrained("./my_trained_stt_model")
# print("\nSUCCESS! Model saved in directory: ./my_trained_stt_model")