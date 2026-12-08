// One shared audio element so only one recording plays at a time.
const audio = new Audio();
audio.preload = 'none';

export const player = $state({ current: '', playing: false });

audio.onplay = () => (player.playing = true);
audio.onpause = audio.onended = () => (player.playing = false);

export function toggle(id: string, src: string): void {
  if (player.current === id && !audio.paused) {
    audio.pause();
    return;
  }
  if (player.current !== id) {
    audio.src = src;
    player.current = id;
  }
  void audio.play();
}
