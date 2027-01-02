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

export function canPublishSource(participant, source) {
  const sources = participant?.permissions?.canPublishSources;
  return !Array.isArray(sources) || sources.includes(source);
}

export function sourceBlocked(participant, source) {
  const sources = participant?.permissions?.canPublishSources;
  return Array.isArray(sources) && !sources.includes(source);
}
