#!/usr/bin/env bash
# Démarre un serveur RTSP de test (mediamtx) et y pousse deux flux (outil de développement).
set -u
cd "$(dirname "$0")/.." || exit 1

./build/tools/mediamtx.exe ./build/tools/mediamtx.yml >/dev/null 2>&1 &
MTX=$!
sleep 2

ffmpeg -hide_banner -loglevel error -re -stream_loop -1 -i build/media/cam1.mp4 \
    -c copy -rtsp_transport tcp -f rtsp rtsp://127.0.0.1:8554/cam1 &
PID1=$!
ffmpeg -hide_banner -loglevel error -re -stream_loop -1 -i build/media/cam2.mp4 \
    -c copy -rtsp_transport tcp -f rtsp rtsp://127.0.0.1:8554/cam2 &
PID2=$!

echo "Serveur RTSP de test prêt : rtsp://127.0.0.1:8554/cam1 et /cam2 (pid $MTX)"
wait $PID1 $PID2
