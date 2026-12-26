"""Records every line the TV says into voice.mp3 + voice.json (which second each line starts at, and how long it is).
Run again after adding words or questions to index.html:

  pip install kokoro-onnx soundfile          (ffmpeg is needed too)
  download kokoro-v1.0.int8.onnx and voices-v1.0.bin from
  https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0
  python tools/make_voice.py host path/to/models      (host, british or friend)
"""
import json, os, re, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

SR, GAP = 24000, .15
VOICES = {'host': ('am_puck', 1.12, 'en-us', '!'), 'british': ('bm_george', 1.05, 'en-gb', '.'), 'friend': ('af_heart', 1.08, 'en-us', '.')}
LINES = {
 'host': {
  'start': ['Get ready!'], 'new': ['New question!', 'Switch it up!', 'Here we go!'], 'twist': ['Now, the opposite!'], 'combo': ['Two things at once!'],
  'last': ['One heart left!', 'Careful now!', 'Last chance!'], 'fire': ['You are on fire!', 'Unstoppable!', 'Somebody stop them!'],
  'saved': ['Saved by the shield!', 'Ooh, lucky!'], 'oof': ['Ohhh, so close!', 'Oh no!', 'Really?', 'Ouch!'],
  'fast': ['Lightning fast!', 'Wow, speedy!'], 'all': ['Everybody got it!', 'Big brains!', 'Too easy!'],
  'out': ['And they are out!', 'Out you go!'], 'outs': ['A few of you are out!'], 'comeback': ['Comeback time!'], 'duel': ['Only two left. This is it.'],
  'win': ['We have a winner!'], 'tie': ["It's a tie!"], 'over': ['Game over!']},
 'british': {
  'start': ['Do try to keep up.'], 'new': ['Right then.', 'New question.', 'Moving on.'], 'twist': ['Now, the opposite.'], 'combo': ['Two things at once.'],
  'last': ['One heart left.', 'I would be careful.', 'Last chance.'], 'fire': ['Well, look at you.', 'Rather good, actually.'],
  'saved': ['Saved by the shield.', 'How lucky.'], 'oof': ['Oh dear.', 'No.', 'Really?', 'Bold guess.'],
  'fast': ['That was quick.', 'Someone is keen.'], 'all': ['Everyone. Well done.', 'Too easy, clearly.'],
  'out': ['And off you go.', 'Goodbye.'], 'outs': ['Several goodbyes.'], 'comeback': ['A little charity.'], 'duel': ['And then there were two.'],
  'win': ['And that, somehow, is our winner.'], 'tie': ['A tie. How polite.'], 'over': ['Game over.']},
 'friend': {
  'start': ['Okay, ready?'], 'new': ['Okay, new one!', 'Forget that!', 'Next one!'], 'twist': ['Now, the opposite!'], 'combo': ['Two things at once!'],
  'last': ['One heart left!', 'Careful!', 'Last chance!'], 'fire': ['Ooh, nice streak!', 'You are so good at this!'],
  'saved': ['Phew, saved!', 'Lucky!'], 'oof': ['Aww, nope!', 'Oh no!', 'So close!', 'Oops!'],
  'fast': ['Wow, that was quick!', 'So fast!'], 'all': ['Everyone got it!', 'Yay, all of you!'],
  'out': ['Aww, bye bye!', 'Thanks for playing!'], 'outs': ['Aww, bye bye, you lot!'], 'comeback': ['Here, have some help!'], 'duel': ['Ooh, just two of you left.'],
  'win': ['Yay, we have a winner!'], 'tie': ["Aww, it's a tie!"], 'over': ['Game over!']}}

def main(who, models):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    html = open(os.path.join(root, 'index.html'), encoding='utf-8').read()
    voice, speed, lang, end = VOICES[who]
    jobs = [(f'{k}/{i}', t) for k, v in LINES[who].items() for i, t in enumerate(v)]
    rules = re.findall(r"\{id:'(\w+)',[^\n]*?say:(['\"])(.*?)\2", html) + re.findall(r"combo\('(\w+)',\s*(?:'[^']*'|\"[^\"]*\"),\s*(['\"])(.*?)\2", html)
    jobs += [('q:' + r[0], r[2]) for r in rules]
    raw = html[html.index('const RAW_ITEMS'):html.index('const ITEMS')]
    jobs += [('w:' + n, n.replace('T-Rex', 'Tee Rex') + end) for n in re.findall(r'"([^"|]+)(?:\|[^"]*)?"', raw)]
    k = Kokoro(os.path.join(models, 'kokoro-v1.0.int8.onnx'), os.path.join(models, 'voices-v1.0.bin'))
    audio, clips, at = [np.zeros(int(SR * GAP))], {}, GAP
    for key, text in jobs:
        a, _ = k.create(text, voice=voice, speed=speed, lang=lang)
        loud = np.where(np.abs(a) > .012)[0]
        a = a[max(0, loud[0] - 240):loud[-1] + 1200]
        rms = np.sqrt(np.mean(a[np.abs(a) > .02] ** 2))
        a = np.tanh(a * .2 / rms)                                  # every line equally loud
        clips[key] = [round(at, 3), round(len(a) / SR, 3)]
        audio += [a, np.zeros(int(SR * GAP))]; at += len(a) / SR + int(SR * GAP) / SR
    with tempfile.TemporaryDirectory() as d:
        sf.write(d + '/v.wav', np.concatenate(audio), SR)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', d + '/v.wav', '-ac', '1', '-b:a', '56k', os.path.join(root, 'voice.mp3')], check=True)
    json.dump(clips, open(os.path.join(root, 'voice.json'), 'w'), separators=(',', ':'))
    words = [c[1] for n, c in clips.items() if n.startswith('w:')]
    print(len(jobs), 'lines,', len(words), 'words, longest word', max(words), 's, total', round(at), 's')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
