"""Run from the project folder:  streamlit run prototype/streamlit_app.py"""
import os
import tempfile

import streamlit as st

from analysis import analyze_speech, analyze_video

VIDEO_TYPES = (".mp4", ".webm", ".mov", ".avi")

st.title("Synterview speech and video analysis")
st.caption("Measurements and observations are shown separately. Nothing is combined into a score.")

question = st.text_input("Interview question (optional, used for relevance)")
upload = st.file_uploader("Recording of one answer", type=["wav", "mp3", "m4a", "ogg", "flac", "mp4", "webm", "mov", "avi"])

if upload and st.button("Analyse"):
    suffix = os.path.splitext(upload.name)[1].lower()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp:
        temp.write(upload.getbuffer())
    try:
        with st.spinner("Transcribing and measuring..."):
            speech = analyze_speech(temp.name, question)
        st.subheader("Transcript")
        st.write(speech["transcript"] or "No speech was recognised.")
        st.subheader("Speech measurements")
        st.json(speech["metrics"])
        st.subheader("Words (lexical level)")
        st.json(speech["lexical"])
        if speech["similarity"] is not None:
            st.subheader("Meaning (semantic level)")
            st.metric("Cosine similarity to the question", speech["similarity"])

        if suffix in VIDEO_TYPES:
            with st.spinner("Looking at the video..."):
                video = analyze_video(temp.name)
            if video:
                st.subheader("Camera-based indicators")
                st.caption("These describe what the camera saw. They do not measure attention or confidence.")
                st.json(video)
    finally:
        os.unlink(temp.name)
