/* Unpacks world.bin and world-fine.bin beside the page. Made by tools/pack.mjs. */
onmessage = async (e) => { try {
  const r = await fetch(e.data, { priority: 'low' }); if (!r.ok) throw 0; const buf = await new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(), n = new DataView(buf).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), b = new Uint8Array(buf); let o = 4 + n;
  const shorts = (c) => { const a = new Int16Array(c); for (let i = 0; i < c; i++) a[i] = b[o + i] | (b[o + c + i] << 8); o += c * 2; return a; }, P = head.points, x = shorts(P), y = shorts(P), z = shorts(P), c = shorts(P), at = new Int16Array(P * 4), tint = new Uint8Array(P * 4), heads = []; let i = 0;
  for (const [m, k] of head.heads) { let X = 0, Y = 0, Z = 0; heads.push([m, k, i]); for (const end = i + k; i < end; i++) { at[i * 4] = X += x[i]; at[i * 4 + 1] = Y += y[i]; at[i * 4 + 2] = Z += z[i]; const q = c[i]; tint[i * 4] = ((q >> 10) & 31) * 8.2; tint[i * 4 + 1] = ((q >> 5) & 31) * 8.2; tint[i * 4 + 2] = (q & 31) * 8.2; tint[i * 4 + 3] = (i * 97) & 255; } }
  const out = { head, set: { at, tint, heads } }; if (head.way) { const w = shorts(head.way * 3); out.way = new Float32Array(w.length); for (let k = 0; k < w.length; k++) out.way[k] = k < 3 ? head.begin[k] : out.way[k - 3] + w[k] / 50; out.body = b.slice(o); }
  postMessage(out, [out.set.at.buffer, out.set.tint.buffer, ...(out.way ? [out.way.buffer, out.body.buffer] : [])]);
} catch { postMessage(null); } };
