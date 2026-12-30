Shrimmy.ai

Turns a long podcast into 5 to 7 short clips, ready to post. You give it a recording, and it finds the strongest moments, cuts them out, and writes a headline and a short article for each one.

The app screen still shows the working name "Clip It Pro".

What you get for each clip
The clip itself: MP4 for video, MP3 for audio
A headline and the strongest quote
A mini-article of 100 to 150 words
The platforms it fits best, such as YouTube Shorts or LinkedIn

You can also download everything as one JSON file, including the full transcript. Past runs are listed under Project History.

How it works
Recording (upload or Google Drive link)
        |
        v
Audio only, compressed         ffmpeg
        |
        v
Transcript with timestamps     OpenAI Whisper
        |
        v
Best moments, as JSON          GPT-4o
        |
        v
Clips                          moviepy

Whisper accepts files up to 25 MB, and podcast videos are far bigger. So the app pulls out only the audio and compresses it, at about 20 MB per hour. If that is still too large, it splits the audio into parts, transcribes each one, and shifts the timestamps so they match the original recording.

Run it locally

You need Python 3.13, ffmpeg (including ffprobe) and an OpenAI API key.

bash
git clone https://github.com/Amirshrim/Shrimmy.ai.git
cd Shrimmy.ai

brew install ffmpeg              # macOS
pip install -r requirements.txt

cp .env.example .env             # then add your OPENAI_API_KEY
streamlit run app.py

Open http://localhost:8501. Only OPENAI_API_KEY is used. Each run calls the OpenAI API, which costs money.

Supported files: mp3, mp4, wav, m4a, mov, avi, webm, ogg. A Google Drive link has to be shared as "Anyone with the link can view".

Project structure
File	What it does
app.py	The Streamlit screens, the run steps and the history
modules/downloader.py	Gets the file from Google Drive or an upload
modules/transcriber.py	Extracts the audio, splits it and sends it to Whisper
modules/analyzer.py	The GPT-4o prompt that picks the moments
modules/editor.py	Cuts the clips
Known limits
Clips and history are saved under /tmp, so they can disappear after a restart.
It is built for one user at a time. Two runs at once would share the same temp folder.
The "viral" label comes only from the order GPT-4o ranked the clips. It is not a prediction based on data.
There are no automated tests yet.
Built with

Python, Streamlit, OpenAI Whisper, GPT-4o, ffmpeg, moviepy
