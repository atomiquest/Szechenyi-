// Words of the interface. Viewpoint names and captions are in scene_data.js.
export const T = {
  en: {
    page: 'Széchenyi after sunset', title: ['Széchenyi', 'after sunset'],
    intro: 'Steam rises from the hot water, and the shadows of the statue, a lamp and the fence hang in the air. You can walk right up to them.',
    loading: 'Loading the courtyard', loadingPart: p => `Loading the courtyard: ${p}%`, loadingSize: (p, a, b) => `Loading the courtyard: ${p}%, ${a} of ${b}\u00a0MB`, lampsOn: 'Switching on the floodlights',
    enter: 'Enter the courtyard', retry: 'Try again',
    errorLoad: 'The courtyard did not load completely. Check your connection and try again.',
    errorGl: 'Your browser could not start WebGL 2. Turn on hardware acceleration in its settings, or open this page in another browser.',
    credit: { bath: 'Building measured from', by: 'by', statues: 'Statues after Dezső Lányi and János Horvay, with parts from' },

    controls: 'Controls', mouse: 'mouse', hintWalk: 'walk, faster with Shift', hintLook: 'look around', right: 'right button', hintZoom: 'look closer', hintPlaces: 'places in the courtyard', hintPanel: 'light and steam', hintFree: 'free the mouse, click to take it back', hintHelp: 'help,', hintSound: 'sound',
    relook: 'Click to look around', relookNote: 'Then just move the mouse. Esc gives it back.',
    touchWalk: 'Drag here to walk. The further you pull, the faster you go.', touchLook: 'Drag here to look around.', touchPinch: 'Spread two fingers to look closer.', zoomBack: 'Back to the normal view',
    waterIn: 'Get into the water', waterOut: 'Get out of the water', waterInShort: 'Into the water', waterOutShort: 'Out of the water',
    // said when E is pressed in the water too far from any way out: where the nearest steps are as the visitor looks (ahead, right, behind, left)
    waterFar: ['Wade to the steps ahead of you to get out.', 'Wade to the steps on your right to get out.', 'Wade to the steps behind you to get out.', 'Wade to the steps on your left to get out.'], waterFarAny: 'Wade to the steps at the edge of the pool to get out.',
    arms: 'Raise your arms', armsTip: 'Hold F or this button and your shadow waves its arms',
    places: 'Places', placesAll: 'Places in the courtyard', placeKey: n => `Key ${n}`,

    panel: 'Light and steam', close: 'Close', clock: 'Time of day',
    nightfall: 'The lights come on', nightfallTip: 'Watch the lights come on: from dusk at 15:50 to the shadows in the steam at 16:19', nightfallStop: 'Stop', nightfallWait: 'One moment', hintNightfall: 'the lights come on, again to stop',
    // said while the clock runs: [from this minute after midnight, words]
    dusk: [[950, '15:50. Dusk. The sun is setting behind the gate.'], [960, '16:00. The lamps come on.'], [964, '16:04. Fairy lights in the firs, then the lamps in the pools.'],
      [967, '16:07. The floodlights strike: weak and pale at first, they need a few minutes.'], [973, '16:13. The last one strikes behind Leda. From the far side her shadow rises in the steam.'],
      [976, '16:16. Now the light is strong enough: shadows hang in the steam.']],
    density: 'Steam density', wind: 'Wind', beams: 'Floodlight brightness', exposure: 'Exposure',
    lamps: 'Floodlights', spot: { wing_r: 'Right wing', roof_r: 'Leda from the roof', roof_l: 'Venus from the roof', fence: 'By the fence', leda: 'Behind Leda', wing_l: 'Left wing' },
    sources: 'Show where the floodlights are',
    mouseLook: 'Mouse', sensitivity: 'Mouse speed', invertY: 'Reverse up and down',
    gpuTitle: name => `Running on built-in graphics (${name})`,
    gpuNote: 'If this computer also has a separate graphics card, the picture can be much sharper and faster. In Windows open Settings, System, Display, Graphics, pick this app or browser, choose Options, High performance, then restart it.',
    rays: 'Ray tracing', rayLevel: { off: 'Off', reflections: 'Reflections', full: 'Full' },
    raysNote: 'Real reflections, soft shadows and light that bounces off the walls. Needs a strong graphics card.',
    raysLoading: p => `Loading ray tracing: ${p}%`, raysBuild: 'Preparing ray tracing', raysFail: 'Ray tracing could not start on this graphics card.',
    photo: 'Ray-traced photo', photoTip: 'Freezes the moment and traces it ray by ray until the picture is clean', photoPass: (n, m) => n < m ? `${n} of ${m} passes` : `${n} passes, finished`, photoSave: 'Save picture', photoSaved: 'Picture saved', photoNoSave: 'The picture could not be saved here.', photoBack: 'Back', hintPhoto: 'ray-traced photo',
    quality: 'Picture quality', level: { low: 'Low', medium: 'Medium', high: 'High', max: 'Maximum' },
    sound: 'Sound', soundOn: 'Sound on', soundOff: 'Sound off', fullOn: 'Full screen', fullOff: 'Exit full screen',
    percent: n => `${n}%`, fps: n => `Frames per second: ${n}`,
  },
};

export const lang = 'en';
// t('close'), t('spot.leda'), t('fps', 42)
export function t(key, ...args) { const v = key.split('.').reduce((o, k) => o?.[k], T.en) ?? key; return typeof v === 'function' ? v(...args) : v; }
export const both = key => T.en[key];
export const say = v => v ?? '';
export const num = (v, digits = 0) => v.toFixed(digits);
export const onLang = () => () => {};
if (typeof document !== 'undefined') { document.documentElement.lang = lang; document.title = T.en.page; }
