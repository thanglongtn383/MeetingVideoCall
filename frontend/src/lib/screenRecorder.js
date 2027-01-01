const FPS = 24;
const CHUNK_MS = 5000;

function pickMimeType() {
  const candidates = ["video/webm;codecs=vp8,opus", "video/webm;codecs=vp9,opus", "video/webm"];
  if (typeof MediaRecorder === "undefined") return "";
  return candidates.find((type) => MediaRecorder.isTypeSupported(type)) || "";
}

export function screenRecordingSupported() {
  return typeof MediaRecorder !== "undefined" && Boolean(navigator.mediaDevices?.getDisplayMedia);
}

export async function startScreenRecording({ onChunk, onError, onEnded }) {
  const stream = await navigator.mediaDevices.getDisplayMedia({
    video: { frameRate: FPS },
    audio: true,
  });
  const mimeType = pickMimeType();
  const recorder = new MediaRecorder(stream, mimeType ? { mimeType, videoBitsPerSecond: 2500000 } : undefined);

  let queue = Promise.resolve();
  let stopping = null;

  recorder.ondataavailable = (event) => {
    if (!event.data || event.data.size === 0) return;
    queue = queue
      .then(() => onChunk(event.data))
      .catch((err) => onError?.(err));
  };

  function stop() {
    if (!stopping) {
      stopping = new Promise((resolve) => {
        const finish = async () => {
          await queue;
          stream.getTracks().forEach((track) => track.stop());
          resolve();
        };
        if (recorder.state === "inactive") {
          finish();
        } else {
          recorder.onstop = finish;
          recorder.stop();
        }
      });
    }
    return stopping;
  }

  stream.getVideoTracks()[0]?.addEventListener("ended", () => {
    stop().then(() => onEnded?.());
  });

  recorder.start(CHUNK_MS);
  return { stop };
}
