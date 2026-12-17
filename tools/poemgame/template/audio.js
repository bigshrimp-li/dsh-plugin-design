"use strict";
// Only bundled for earlier editions that use narration.
function setupPlayback() {
  let muted = false;
  Object.assign(sym, {
    sound: "M3 9h4l5-4v14l-5-4H3ZM16 8q4 4 0 8M19 5q7 7 0 14",
    mute: "M3 9h4l5-4v14l-5-4H3ZM16 10l5 5M16 15l5-5",
    play: "M6 4l13 8-13 8Z",
    stop: "M5 5h14v14H5Z",
  });
  let audioCtx = null,
    player = null,
    speechButton = null,
    readKey = 0;
  function soundLabel() {
    $("sound").innerHTML =
      icon(muted ? "mute" : "sound") + "<span>" + (muted ? "静音" : "音效") + "</span>";
    $("sound").setAttribute("aria-pressed", String(!muted));
  }
  function chime(success = false) {
    if (muted || !window.AudioContext) return;
    try {
      audioCtx ??= new AudioContext();
      audioCtx.resume();
      (success ? [392, 493.88, 587.33, 783.99] : [523.25]).forEach((f, i) => {
        const o = audioCtx.createOscillator(),
          g = audioCtx.createGain(),
          t = audioCtx.currentTime + i * 0.105;
        o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, t);
        g.gain.exponentialRampToValueAtTime(0.046, t + 0.012);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 1.34);
        o.connect(g).connect(audioCtx.destination);
        o.start(t);
        o.stop(t + 1.4);
      });
    } catch {}
  }
  function stop() {
    readKey++;
    if (player) {
      player.pause();
      player = null;
    }
    if (speechButton) {
      window.speechSynthesis?.cancel();
      speechButton.innerHTML = speechButton.dataset.text;
      speechButton = null;
    }
  }
  function read(mediaKey, text, btn) {
    const same = speechButton === btn;
    stop();
    if (same) return;
    const token = readKey;
    speechButton = btn;
    btn.dataset.text = btn.innerHTML;
    btn.innerHTML = icon("stop") + "停止朗读";
    const end = () => {
      if (token === readKey) stop();
    };
    const fail = () => {
      if (token !== readKey) return;
      end();
      btn.textContent = "本机暂无离线语音";
    };
    if (media[mediaKey]) {
      player = new Audio(media[mediaKey]);
      player.onended = end;
      player.onerror = fail;
      player.play().catch(fail);
      return;
    }
    if (!window.speechSynthesis) return fail();
    const speak = () => {
      if (token !== readKey) return;
      const local = speechSynthesis
        .getVoices()
        .find((v) => v.localService && /^zh[-_]CN/i.test(v.lang));
      if (!local) return fail();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "zh-CN";
      u.voice = local;
      u.rate = 0.79;
      u.onend = end;
      u.onerror = fail;
      speechSynthesis.speak(u);
    };
    if (!speechSynthesis.getVoices().length) setTimeout(speak, 350);
    else speak();
  }
  window.speechSynthesis?.getVoices();
  $("sound").onclick = () => {
    muted = !muted;
    stop();
    soundLabel();
    save();
    if (!muted) chime();
  };

  return {
    get muted() {
      return muted;
    },
    set muted(value) {
      muted = value;
    },
    names: ["观景", "听吟"],
    init: soundLabel,
    chime,
    stop,
    label: (open) =>
      open ? icon("play") + "听邻句" : icon("sound") + (cinema ? "听吟 · 第二提示" : "第二条提示"),
    guide: "先看画中景，再听相邻的诗句。",
    help: "朗读为合成语音，离线语音不可用时请读字幕。",
    hint: (e) => read("hint" + e.id, e.hints[1].quote, $("more")),
    button: '<button class="small" id="recite">' + icon("play") + "朗读全诗</button>",
    bind(e) {
      $("recite").onclick = () =>
        read("voice" + e.id, e.title + "。" + e.author + "。" + e.text, $("recite"));
    },
  };
}
