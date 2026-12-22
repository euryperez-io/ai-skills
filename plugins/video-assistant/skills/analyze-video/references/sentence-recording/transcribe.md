# Recording by sentences: the files and their transcription

When the creator records the rows of the "For recording" table of `script.md` (an idea of one to three short sentences, called "sentence" below) and repeats each one several times, or records without a script and says the same idea several times (then each idea the edit keeps is a row), the work is: transcribe each repetition, assign each take to its sentence, decide what to do with the improvised material, prepare the choice of the best take with the exact cut of each one, audit those cuts, let the user choose, and hand the editing step the chosen take of each sentence.

## The files, as the camera wrote them

The recording arrives as it came out of the camera: any names (`DJI_20261220_0001_D.MP4`), any number of files, one sentence spread over several files or several sentences in one, retakes in a later file, gaps in the camera's numbering and files with nothing usable. A file's name, its place among the others and the number of files say nothing about which sentence it holds; only what is said in it does. Never ask the user to rename, sort, split or explain the files, and never wait for one file per row or for names that follow the script: the transcripts (sections 1 to 3, in this file and `references/sentence-recording/sentences.md`) say which take is which sentence, and the work goes on with them. If the workspace renames files when they move into `<rec>`, that happens before transcribing, and never by clip.

The only question about the material is a row of the script that no take says at all: ask whether to record it or to go on without it, naming the row and its sentence. Report, with the takes, the map file → rows (each file with the rows and take numbers it feeds; a file that feeds none, with the reason: no voice, an improvisation, only discarded takes) and the favorite of each row.

## 1. Transcribe take by take

```bash
takes.sh <rec> <analysis> [language] ["Name1, term2"]
```

Splits each repetition by the speech stretches that Silero VAD detects (`vad.py`, local) and runs Whisper on each take separately. Silero tells speech from noise, so the split does not depend on the recording level or on room noise, discards stretches without voice and separates two repetitions said with only a breath between them. Repetitions said less than 0.6 s apart come out as one stretch, and Whisper then usually transcribes only the first: when a take's voice goes on more than 0.9 s past its last word, or its text repeats a sentence, the script splits that stretch again with a 0.25 s gap and transcribes each part as its own take (a finer gap from the start would cut sentences at their inner pauses). On the whole clip, Whisper merges the repetitions into one line and invents text in the silences (YouTube filler such as "subscribe to the channel", the prompt's vocabulary); that is why it is transcribed take by take.

It leaves `takes.md` (file, take, time, duration and text; takes are numbered across all the files, so the takes of one sentence can come from any file without two sharing a number) and `takes.json` (the same, with the time of each word relative to the clip and the language of the take; a take without real speech has the text `(no voice or noise)`). The first word of each take in `takes.json` starts about 0.25 s before the voice, the air the script adds before every take: cut from the start of the take, not from its first word.

A segment counts as invented when Whisper's confidence is low, the text loops, it echoes the prompt or it is a known YouTube filler phrase (add local phrases to `fillerPhrases` in `video-assistant.json`); in a language written in the Latin alphabet (the requested one, or the one Whisper detects), also when it has letters of another script. Symbols and punctuation never count, and languages written in other scripts skip that last test. Identical repetitions said back to back in one stretch can trip the loop test (Whisper's compression ratio goes above 2.4): the take comes out as `(no voice or noise)` although Silero found voice, and the script does not split it again; for that clip, take the text and word times from the whole-clip pass of `analyze.sh`. Language, vocabulary and backend work as in `transcribe.sh` (`transcription.language`, `transcription.vocabulary`, `TRANSCRIBE_COMMAND`). To see the framing, `frames.sh` on one or two clips is enough.

## See also

- `references/sentence-recording/sentences.md`: assigning the takes to their sentences
