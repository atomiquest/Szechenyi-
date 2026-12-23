// Viewpoints, people and small objects for the plan that layout.js has chosen.
import { PLAN } from './layout.js';
import * as v1 from './scene_data_v1.js';
import * as v4 from './scene_data_v4.js';

const D = PLAN === '4' ? v4 : v1;
export const { VIEWS, BATHERS, EXTRA, SCANS, LIGHTMAPS } = D;
export const ALONE = !!D.ALONE || !Object.keys(D.BATHERS).length;      // nobody but the visitor: no guests, no voices
