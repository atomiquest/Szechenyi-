// The plan of the courtyard. ?plan=4 or ?plan=1 in the address picks a version by hand.
import v1 from './layout_v1.js';
import v4 from './layout_v4.js';

const DEFAULT = '4', q = typeof location === 'undefined' ? null : new URLSearchParams(location.search).get('plan');
export const PLAN = globalThis.BATH_PLAN || q || DEFAULT;
export default PLAN === '4' ? v4 : v1;
