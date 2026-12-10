let audioContext: AudioContext | null = null;
let alarmUntil = 0;

export async function enableCriticalAlarm(): Promise<void> {
  audioContext ??= new AudioContext();

  if (audioContext.state !== 'running') {
    await audioContext.resume();
  }
  if (audioContext.state !== 'running') {
    throw new Error('Browser audio is not available for the critical defect alarm.');
  }

  playCriticalAlarm();
}

export function playCriticalAlarm(): void {
  if (!audioContext || audioContext.state !== 'running') {
    throw new Error('Enable the critical defect alarm before starting an inspection.');
  }

  const now = audioContext.currentTime;
  if (now < alarmUntil) return;

  const oscillator = audioContext.createOscillator();
  const gain = audioContext.createGain();
  oscillator.type = 'sine';
  oscillator.frequency.setValueAtTime(880, now);
  oscillator.connect(gain);
  gain.connect(audioContext.destination);

  gain.gain.setValueAtTime(0, now);
  for (let pulse = 0; pulse < 3; pulse += 1) {
    const start = now + pulse * 0.28;
    gain.gain.setValueAtTime(0, start);
    gain.gain.linearRampToValueAtTime(0.2, start + 0.02);
    gain.gain.setValueAtTime(0.2, start + 0.16);
    gain.gain.linearRampToValueAtTime(0, start + 0.19);
  }

  alarmUntil = now + 0.84;
  oscillator.start(now);
  oscillator.stop(alarmUntil);
}
