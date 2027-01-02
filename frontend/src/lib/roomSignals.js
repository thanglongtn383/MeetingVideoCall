const encoder = new TextEncoder();
const decoder = new TextDecoder();

export const SIGNAL_TOPICS = {
  controls: "controls",
  hand: "hand",
  reaction: "reaction",
};

export function publishSignal(room, topic, message) {
  return room.localParticipant.publishData(encoder.encode(JSON.stringify(message)), {
    reliable: true,
    topic,
  });
}

export function readSignal(payload) {
  try {
    return JSON.parse(decoder.decode(payload));
  } catch {
    return null;
  }
}

export function isHostIdentity(identity, hostId) {
  return Boolean(identity) && identity.startsWith(`${hostId}-`);
}

const PROTO_TRACK_SOURCE = {
  camera: 1,
  microphone: 2,
  screen_share: 3,
  screen_share_audio: 4,
};

function sourceListed(entry, source) {
  return entry === source || entry === PROTO_TRACK_SOURCE[source];
}

export function canPublishSource(participant, source) {
  const permissions = participant?.permissions;
  if (!permissions) return true;
  if (permissions.canPublish === false) return false;
  const sources = permissions.canPublishSources;
  if (!Array.isArray(sources) || sources.length === 0) return true;
  return sources.some((entry) => sourceListed(entry, source));
}

export function sourceBlocked(participant, source) {
  return !canPublishSource(participant, source);
}
