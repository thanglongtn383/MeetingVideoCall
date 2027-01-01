import { Track } from "livekit-client";

export function trackKey(identity, source) {
  return `${identity}|${source}`;
}

export function keyOf(track) {
  return trackKey(track.participant.identity, track.source);
}

export function isSelfCamera(track) {
  return track.participant.isLocal && track.source === Track.Source.Camera;
}

export function trackLabel(track) {
  const name = track.participant.isLocal ? "bạn" : track.participant.name || track.participant.identity;
  return track.source === Track.Source.ScreenShare ? `Màn hình của ${name}` : `Camera của ${name}`;
}