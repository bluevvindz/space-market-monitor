// Textured Earth for the globe: NASA Blue Marble by day, Black Marble city lights by night, lit by the
// real sun. Drawn with WebGL on a canvas under the 2D satellite layer, using the same orthographic
// projection as proj() in app.js. Returns null when WebGL or the images are unavailable, so the page
// falls back to the dotted globe.
const VS = `attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}`;
const FS = `precision highp float;
uniform vec2 uC;uniform float uR;uniform float uLon0;uniform float uLat0;uniform float uSunLat;uniform float uSunLon;uniform float uLook;
uniform sampler2D uDay;uniform sampler2D uNight;
const float PI=3.14159265;
void main(){
  vec2 q=(gl_FragCoord.xy-uC)/uR;float r2=dot(q,q);if(r2>1.)discard;
  float z=sqrt(1.-r2),x=q.x,y=q.y;
  float sp=y*cos(uLat0)+z*sin(uLat0);float lat=asin(clamp(sp,-1.,1.));
  float lon=uLon0+atan(x,z*cos(uLat0)-y*sin(uLat0));
  vec2 uv=vec2(fract(lon/(2.*PI)+.5),.5-lat/PI);
  vec3 day=texture2D(uDay,uv).rgb;vec3 nt=texture2D(uNight,uv).rgb;
  float sunh=sin(lat)*sin(uSunLat)+cos(lat)*cos(uSunLat)*cos(lon-uSunLon);
  float lit=smoothstep(-.08,.12,sunh);
  vec3 dayC=day*(.45+.55*smoothstep(0.,.45,sunh));
  vec3 col=mix(nt*vec3(.75,.68,.62),dayC*.85,lit);
  if(uLook>.5){float g=dot(dayC,vec3(.3,.59,.11));vec3 dm=mix(vec3(g),dayC,.3)*vec3(.8,.88,1.)*.62;
    col=mix(nt*vec3(.32,.33,.36),dm,lit);}
  col*=.62+.38*z;
  col+=vec3(.12,.3,.6)*pow(1.-z,2.5)*(.35+.65*lit);
  gl_FragColor=vec4(col*.9,1.);
}`;

export function earthGL(canvas, wide) {
  const gl = canvas.getContext('webgl', { premultipliedAlpha: false, antialias: true, alpha: true });
  if (!gl) return null;
  const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; };
  const pr = gl.createProgram();
  try { gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); } catch (e) { return null; }
  gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return null;
  gl.useProgram(pr);
  const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  const U = n => gl.getUniformLocation(pr, n);
  const size = wide && gl.getParameter(gl.MAX_TEXTURE_SIZE) >= 4096 ? 4096 : 2048;
  let ready = 0;
  const tex = (unit, url, name) => new Promise((res, rej) => {
    const im = new Image(); im.onload = () => {
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, im);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.uniform1i(U(name), unit); ready++; res();
    }; im.onerror = rej; im.src = url;
  });
  const loaded = Promise.all([tex(0, `data/tex/earth-day-${size}.jpg`, 'uDay'), tex(1, `data/tex/earth-night-${size}.jpg`, 'uNight')]);
  return {
    loaded,
    get ready() { return ready === 2; },
    draw(W, H, dpr, GX, GY, R, lon0, lat0, sunLat, sunLon) {
      if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) { canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); }
      gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      if (ready < 2) return;
      gl.uniform2f(U('uC'), GX * dpr, canvas.height - GY * dpr); gl.uniform1f(U('uR'), R * dpr);
      gl.uniform1f(U('uLon0'), lon0); gl.uniform1f(U('uLat0'), lat0); gl.uniform1f(U('uSunLat'), sunLat); gl.uniform1f(U('uSunLon'), sunLon); gl.uniform1f(U('uLook'), /look=b/.test(location.search) ? 1 : 0);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    },
  };
}
