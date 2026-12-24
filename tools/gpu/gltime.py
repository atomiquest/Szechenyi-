"""&gltime in the query of info.py or pagetest.py: which shader program costs time at the start of the page.

Every program gets its name (three.js writes it into the shader), the time from linkProgram until the link is complete (asked every 25 ms
without waiting, beside what the page itself asks), and the time its first draw takes to be carried out (a gl.finish() after it: under
Direct3D a shader can be compiled again at its first draw). Where one material was built more than once, the lines by which the builds
differ. Also every WebGL call that itself took more than 30 ms.
"""
import sys

JS = """(() => { const P = WebGL2RenderingContext.prototype, T = window.GLT = { progs: [], calls: [] }, src = new WeakMap(), info = new WeakMap(); let cur = null;
  const wrap = (n, f) => { const o = P[n]; if (o) P[n] = function (...a) { return f.call(this, o, a); }; };
  wrap('shaderSource', function (o, a) { src.set(a[0], String(a[1])); return o.apply(this, a); });
  const WORDS = ['fanSeen', 'mirrorSmear', 'poolMap', 'uShadowAtlas', 'uSteam', 'bvh', 'uBvh', 'traceRay', 'cobble', 'uDrops', 'aDrop', 'caustic', 'uHistory', 'uBloom', 'tonemap', 'uSkyTex', 'instanceMatrix'], pend = [];
  wrap('attachShader', function (o, a) { const s = src.get(a[1]) || '', m = /#define SHADER_NAME ([^\\n]*)/.exec(s); let r = info.get(a[0]); if (!r) { r = { name: '', chars: 0, words: [] }; info.set(a[0], r); }
    if (m && !r.name) r.name = m[1].trim(); r.chars += s.length; (r.src = r.src || []).push(s); for (const w of WORDS) if (s.includes(w) && !r.words.includes(w)) r.words.push(w); return o.apply(this, a); });
  wrap('linkProgram', function (o, a) { const r = info.get(a[0]) || { name: '?', chars: 0, words: [] }; info.set(a[0], r); r.at = Math.round(performance.now()); r.t = performance.now(); const v = o.apply(this, a); T.progs.push(r); pend.push([this, a[0], r]); return v; });
  const GP = P.getProgramParameter;      // when is each link really complete? asked every 25 ms without waiting (KHR_parallel_shader_compile), beside what the page itself asks
  setInterval(() => { for (let i = pend.length - 1; i >= 0; i--) { const [gl, p, r] = pend[i]; let v = null; try { v = GP.call(gl, p, 0x91B1); } catch (e) {} if (v === true) { r.done = Math.round(performance.now() - r.t); pend.splice(i, 1); } else if (v === null) pend.splice(i, 1); } }, 25);
  wrap('getProgramParameter', function (o, a) { const t = performance.now(), v = o.apply(this, a), d = performance.now() - t, r = info.get(a[0]);
    if (r && r.link === undefined && r.t !== undefined && ((a[1] === 0x91B1 && v) || a[1] === 0x8B82)) r.link = Math.round(performance.now() - r.t);
    if (d > 30) T.calls.push(['getProgramParameter', Math.round(d), r ? r.name : '']); return v; });
  wrap('useProgram', function (o, a) { cur = a[0] ? info.get(a[0]) || null : null; return o.apply(this, a); });
  for (const n of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements'])
    wrap(n, function (o, a) { const r = cur; if (!r || r.draw !== undefined) return o.apply(this, a); const t = performance.now(), v = o.apply(this, a); P.finish.call(this); r.draw = Math.round(performance.now() - t); r.drawAt = Math.round(t); return v; });
  for (const n of ['readPixels', 'getUniformLocation', 'getError', 'clientWaitSync', 'compileShader', 'getShaderParameter', 'texImage2D', 'texImage3D', 'texSubImage2D', 'texSubImage3D', 'checkFramebufferStatus', 'getBufferSubData', 'getParameter'])
    wrap(n, function (o, a) { const t = performance.now(), v = o.apply(this, a), d = performance.now() - t; if (d > 30) T.calls.push([n, Math.round(d), cur ? cur.name : '']); return v; });
})()"""

READ = "() => ({ progs: GLT.progs.map(r => ({ name: r.name || r.words.join('+') || '?', chars: r.chars, at: r.at, link: r.done !== undefined ? r.done : r.link === undefined ? null : r.link, asked: r.link === undefined ? null : r.link, draw: r.draw === undefined ? null : r.draw, drawAt: r.drawAt, lines: r.chars > 20000 && r.name ? [...new Set((r.src || []).join('\\n').split('\\n').map(l => l.trim()).filter(l => l))] : null })), calls: GLT.calls })"


def report(g, to=sys.stderr, top=16):
    pr = sorted(g['progs'], key=lambda r: -((r['link'] or 0) + (r['draw'] or 0)))
    print('programs: %d, link in all %.1f s, first draws in all %.1f s' % (len(pr), sum(r['link'] or 0 for r in pr) / 1000, sum(r['draw'] or 0 for r in pr) / 1000), file=to)
    for r in pr[:top] + [r for r in pr[top:] if r['name'].startswith(('water', 'steam'))]: print('  %-40s %6d chars  link asked for at %6d ms, complete after %6s ms (the page saw it after %6s), first draw %6s ms (at %s)' % (r['name'][:40], r['chars'], r['at'], r['link'], r['asked'], r['draw'], r['drawAt']), file=to)
    by = {}
    for r in g['progs']:
        if r.get('lines'): by.setdefault(r['name'], []).append(r)
    for name, rs in by.items():                 # the same material built more than once: what differs between the builds
        for i in range(1, len(rs)):
            a, b = set(rs[0]['lines']), set(rs[i]['lines'])
            print('  variants of %s: #1 (%d chars, linked at %d ms, drawn: %s) against #%d (%d chars, linked at %d ms, drawn: %s)' % (name, rs[0]['chars'], rs[0]['at'], rs[0]['draw'] is not None, i + 1, rs[i]['chars'], rs[i]['at'], rs[i]['draw'] is not None), file=to)
            for l in [x for x in rs[0]['lines'] if x not in b][:8]: print('      only in #1: ' + l[:150], file=to)
            for l in [x for x in rs[i]['lines'] if x not in a][:8]: print('      only in #%d: ' % (i + 1) + l[:150], file=to)
    for c in sorted(g['calls'], key=lambda c: -c[1])[:10]: print('  call %-22s %6d ms  %s' % (c[0], c[1], c[2]), file=to)
