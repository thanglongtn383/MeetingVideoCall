const WIDTH = 1280;
const HEIGHT = 720;
const FPS = 24;
const MAX_TILES = 16;
const CHUNK_MS = 5000;

function pickMimeType() {
  const candidates = ["video/webm;codecs=vp8,opus", "video/webm;codecs=vp9,opus", "video/webm"];
  if (typeof MediaRecorder === "undefined") return "";
  return candidates.find((type) => MediaRecorder.isTypeSupported(type)) || "";
}

export function recordingSupported() {
  return typeof MediaRecorder !== "undefined" && typeof HTMLCanvasElement.prototype.captureStream === "function";
}

export class RoomRecorder {
  constructor(room, { onChunk, onError } = {}) {
    this.room = room;
    this.onChunk = onChunk;
    this.onError = onError;
    this.tiles = new Map();
    this.audioNodes = new Map();
    this.queue = Promise.resolve();
    this.stopped = false;
  }

  start() {
    this.canvas = document.createElement("canvas");
    this.canvas.width = WIDTH;
    this.canvas.height = HEIGHT;
    this.ctx = this.canvas.getContext("2d");

    this.audioCtx = new AudioContext();
    this.audioCtx.resume().catch(() => {});
    this.audioDest = this.audioCtx.createMediaStreamDestination();

    this.refreshSources();
    this.sourceTimer = setInterval(() => this.refreshSources(), 1500);
    this.drawTimer = setInterval(() => this.draw(), 1000 / FPS);

    const videoTracks = this.canvas.captureStream(FPS).getVideoTracks();
    const stream = new MediaStream([...videoTracks, ...this.audioDest.stream.getAudioTracks()]);
    const mimeType = pickMimeType();
    this.recorder = new MediaRecorder(stream, mimeType ? { mimeType, videoBitsPerSecond: 2500000 } : undefined);
    this.recorder.ondataavailable = (event) => {
      if (!event.data || event.data.size === 0) return;
      this.queue = this.queue
        .then(() => this.onChunk?.(event.data))
        .catch((err) => this.onError?.(err));
    };
    this.recorder.start(CHUNK_MS);
  }

  collectSources() {
    const participants = [this.room.localParticipant, ...this.room.remoteParticipants.values()];
    const sources = [];
    for (const participant of participants) {
      for (const publication of participant.trackPublications.values()) {
        const mediaStreamTrack = publication.track?.mediaStreamTrack;
        if (!mediaStreamTrack) continue;
        const isScreen = publication.source === "screen_share";
        if (publication.kind === "video") {
          sources.push({ key: publication.trackSid, kind: "video", mediaStreamTrack, priority: isScreen ? 0 : 1 });
        } else if (publication.kind === "audio") {
          sources.push({ key: publication.trackSid, kind: "audio", mediaStreamTrack });
        }
      }
    }
    return sources.sort((a, b) => a.priority - b.priority);
  }

  refreshSources() {
    if (this.stopped) return;
    const sources = this.collectSources();
    const videoKeys = new Set();
    const audioKeys = new Set();

    for (const source of sources) {
      if (source.kind === "video") {
        videoKeys.add(source.key);
        if (!this.tiles.has(source.key)) {
          const element = document.createElement("video");
          element.muted = true;
          element.playsInline = true;
          element.autoplay = true;
          element.srcObject = new MediaStream([source.mediaStreamTrack]);
          element.play().catch(() => {});
          this.tiles.set(source.key, element);
        }
      } else {
        audioKeys.add(source.key);
        if (!this.audioNodes.has(source.key)) {
          const node = this.audioCtx.createMediaStreamSource(new MediaStream([source.mediaStreamTrack]));
          node.connect(this.audioDest);
          this.audioNodes.set(source.key, node);
        }
      }
    }

    for (const [key, element] of this.tiles) {
      if (!videoKeys.has(key)) {
        element.srcObject = null;
        this.tiles.delete(key);
      }
    }
    for (const [key, node] of this.audioNodes) {
      if (!audioKeys.has(key)) {
        node.disconnect();
        this.audioNodes.delete(key);
      }
    }
  }

  draw() {
    const ctx = this.ctx;
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, WIDTH, HEIGHT);

    const elements = [...this.tiles.values()].slice(0, MAX_TILES);
    if (elements.length === 0) {
      ctx.fillStyle = "#8b95ab";
      ctx.font = "32px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("Đang ghi hình...", WIDTH / 2, HEIGHT / 2);
      return;
    }

    const cols = Math.ceil(Math.sqrt(elements.length));
    const rows = Math.ceil(elements.length / cols);
    const cellW = WIDTH / cols;
    const cellH = HEIGHT / rows;

    elements.forEach((element, index) => {
      const x = (index % cols) * cellW;
      const y = Math.floor(index / cols) * cellH;
      if (element.readyState >= 2 && element.videoWidth > 0) {
        const scale = Math.min(cellW / element.videoWidth, cellH / element.videoHeight);
        const w = element.videoWidth * scale;
        const h = element.videoHeight * scale;
        ctx.drawImage(element, x + (cellW - w) / 2, y + (cellH - h) / 2, w, h);
      } else {
        ctx.fillStyle = "#1f2840";
        ctx.fillRect(x + 2, y + 2, cellW - 4, cellH - 4);
      }
    });
  }

  stop() {
    return new Promise((resolve) => {
      if (!this.recorder || this.recorder.state === "inactive") {
        this.cleanup();
        resolve();
        return;
      }
      this.recorder.onstop = async () => {
        await this.queue;
        this.cleanup();
        resolve();
      };
      this.recorder.stop();
    });
  }

  cleanup() {
    this.stopped = true;
    clearInterval(this.sourceTimer);
    clearInterval(this.drawTimer);
    for (const element of this.tiles.values()) element.srcObject = null;
    this.tiles.clear();
    for (const node of this.audioNodes.values()) node.disconnect();
    this.audioNodes.clear();
    this.audioCtx?.close().catch(() => {});
  }
}
