// One shared audio element so only one recording plays at a time.
const audio = new Audio();
audio.preload = 'none';

export const player = $state({ current: '', playing: false, progress: 0 });

audio.onplay = () => (player.playing = true);
audio.onpause = () => (player.playing = false);
audio.onended = () => { player.playing = false; player.progress = 0; };
audio.ontimeupdate = () => (player.progress = audio.duration ? audio.currentTime / audio.duration : 0);

export function toggle(id: string, src: string): void {
  if (player.current === id && !audio.paused) {
    audio.pause();
    return;
  }
  if (player.current !== id) {
    audio.src = src;
    player.current = id;
    player.progress = 0;
  }
  void audio.play();
}
