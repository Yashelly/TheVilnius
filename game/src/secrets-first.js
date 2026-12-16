const quarterTurn = Math.PI / 2;

function ease(t, start, end) {
  const x = Math.min(1, Math.max(0, (t - start) / (end - start)));
  return x * x * (3 - 2 * x);
}

function hold(t, start, arrive, leave, end) {
  return ease(t, start, arrive) - ease(t, leave, end);
}

export const first = {
  score(p) {
    const steel = '#313c40';
    const ivory = '#d9d4bf';
    const red = '#b86458';
    const signal = '#ffae4f';

    for (const x of [-3.15, 3.15]) {
      p.box(x, 0.21, 0, 1.28, 0.42, 1.6, '#77736b');
      p.box(x, 1.84, 0, 0.28, 3.68, 0.39, steel);
      p.box(x, 3.23, 0.16, 1.55, 2.64, 0.32, ivory, 0, 0, x < 0 ? 0.13 : -0.13);
      p.box(x, 3.25, 0.34, 0.66, 0.66, 0.08, x < 0 ? red : steel, 0, 0, Math.PI / 4);
    }
    p.ball(-3.3, 3.51, 0.39, 0.24, 0.24, 0.055, red);
    p.ball(-2.99, 3.51, 0.39, 0.24, 0.24, 0.055, red);
    p.box(0, 2.86, 0.16, 4.65, 1.85, 0.48, steel);
    p.box(0, 2.86, 0.42, 4.28, 1.47, 0.09, '#192528');
    p.text('7 - 7', -0.44, 2.86, 0.482, 2.82, 0.97, signal);
    p.box(1.48, 2.86, 0.481, 1.04, 0.9, 0.024, '#36332b');
    p.box(0, 1.7, 0.06, 7.68, 0.24, 0.42, '#615d54');
    for (const x of [-2.64, -1.32, 0, 1.32, 2.64]) {
      p.box(x, 1.71, 0.295, 0.72, 0.15, 0.028, ivory);
    }
    p.part(1.48, 2.87, 0.522, (g) => {
      g.rod([-0.25, 0.34, 0], [0.26, 0.34, 0], 0.065, signal);
      g.rod([0.26, 0.34, 0], [-0.08, -0.35, 0], 0.065, signal);
    }, (obj, t) => {
      const shown = hold(t, 0.06, 0.34, 0.77, 0.97);
      obj.position.y = 2.87 + (1 - shown) * 1.22;
      obj.scale.setScalar(Math.max(0.001, shown));
      obj.rotation.z = Math.sin(t * Math.PI * 8) * (1 - shown) * 0.4;
    });
  },

  flat(p) {
    const charcoal = '#273137';
    const chrome = '#a4a8a2';
    const paper = '#fff0b0';

    p.box(-0.53, 0.12, -0.06, 6.46, 0.22, 2.68, '#343838');
    p.box(-0.57, 0.31, 0, 6.40, 0.25, 2.3, '#4d5e66');
    p.ball(-0.82, 0.44, 0, 1.97, 0.24, 1.06, charcoal);
    p.box(-0.85, 0.66, 0, 2.30, 0.1, 1.58, '#607582');
    p.box(-0.86, 0.36, 1.17, 5.38, 0.09, 0.07, chrome);
    p.box(2.62, 0.35, 0, 0.12, 0.22, 1.72, chrome);
    p.box(2.7, 0.37, 0, 0.036, 0.105, 0.81, charcoal);
    p.box(-3.77, 0.37, 0, 0.08, 0.11, 1.49, '#98544d');
    for (const x of [-2.66, 1.57]) {
      for (const z of [-1.22, 1.22]) {
        p.ball(x, 0.19, z, 0.58, 0.18, 0.18, '#23282a');
        p.ball(x, 0.2, z * 1.13, 0.34, 0.11, 0.035, chrome);
      }
    }
    p.cyl(3.41, 0.11, 0.05, 0.59, 0.7, 0.22, charcoal);
    p.cyl(3.41, 1.37, 0.05, 0.12, 0.17, 2.58, chrome);
    p.box(3.41, 2.73, 0.05, 0.96, 1.09, 0.71, '#5e746c');
    p.box(3.41, 2.9, 0.43, 0.57, 0.29, 0.065, '#263931');
    p.box(3.41, 2.56, 0.43, 0.59, 0.078, 0.065, charcoal);
    p.part(3.41, 2.55, 0.5, (g) => {
      g.box(0, -1.11, 0, 0.53, 2.22, 0.045, paper);
      for (const y of [-0.35, -0.7, -1.05, -1.4, -1.75]) {
        g.box(-0.035, y, 0.026, 0.33, 0.047, 0.016, '#99865c');
      }
    }, (obj, t) => {
      const length = hold(t, 0.05, 0.53, 0.76, 0.99);
      obj.scale.y = Math.max(0.001, length);
      obj.rotation.x = Math.sin(22 * t) * 0.12 * length;
    });
  },

  hoop(p) {
    const orange = '#f48841';
    const net = '#ffd8a4';

    p.ring(0, 0, 0, 17.5, 0.59, orange, quarterTurn);
    p.part(0, -0.18, 0, (g) => {
      const loops = [
        { radius: 17.45, y: 0, angle: 0 },
        { radius: 14.8, y: -7.3, angle: Math.PI / 8 },
        { radius: 11.7, y: -13.1, angle: 0 },
      ];
      const point = (loop, index) => {
        const a = index * Math.PI / 4 + loop.angle;
        return [Math.cos(a) * loop.radius, loop.y, Math.sin(a) * loop.radius];
      };
      for (let row = 0; row < loops.length - 1; row += 1) {
        for (let i = 0; i < 8; i += 1) {
          const top = point(loops[row], i);
          g.rod(top, point(loops[row + 1], i), 0.15, net);
          g.rod(top, point(loops[row + 1], i + (row === 0 ? -1 : 1)), 0.15, net);
        }
      }
      g.ring(0, -13.1, 0, 11.7, 0.15, net, quarterTurn);
    }, (obj, t) => {
      const drop = hold(t, 0.02, 0.39, 0.75, 0.98);
      obj.scale.y = Math.max(0.001, drop);
      obj.rotation.y = Math.sin(2 * Math.PI * t) * drop * 0.065;
      obj.visible = drop > 0.008;
    });
  },

  shell(p) {
    const ivory = '#e9e1d3';
    const interior = '#8b94a2';
    const brass = '#e4ad55';

    p.ball(-0.65, 0.96, 0.07, 2.04, 0.95, 1.79, ivory);
    p.cyl(-0.65, 1.43, 0.07, 1.88, 1.67, 1.0, ivory);
    p.ball(-0.65, 1.946, 0.07, 1.69, 0.11, 1.57, interior);
    for (let i = 0; i < 10; i += 1) {
      const angle = i * Math.PI / 5;
      const tilt = i % 2 === 0 ? -0.38 : 0.3;
      const tall = i % 3 === 0;
      p.box(-0.65 + 1.8 * Math.cos(angle), tall ? 2.23 : 2.11, 0.07 + 1.65 * Math.sin(angle),
        0.98, tall ? 0.77 : 0.52, 0.28, ivory, 0.12, quarterTurn - angle, tilt);
    }
    p.ball(2.13, 0.54, -0.31, 1.22, 0.54, 1.13, '#d7cdc0');
    p.cyl(2.13, 0.76, -0.31, 0.83, 1.13, 0.65, ivory, -0.15, 0, -0.31);
    p.part(-0.64, 1.85, 0.16, (g) => {
      g.box(0, 0, 0, 1.42, 1.03, 0.12, brass);
      g.rod([-0.65, 0.41, 0.085], [0, -0.03, 0.085], 0.034, '#9d6a41');
      g.rod([0, -0.03, 0.085], [0.65, 0.41, 0.085], 0.034, '#9d6a41');
      g.ball(0, -0.09, 0.105, 0.18, 0.18, 0.045, '#a95850');
    }, (obj, t) => {
      const lift = hold(t, 0.04, 0.38, 0.71, 0.98);
      obj.position.y = 1.85 + 2.54 * lift;
      obj.scale.setScalar(Math.max(0.001, lift));
      obj.rotation.y = Math.sin(Math.PI * 2 * t) * lift * 0.53;
      obj.rotation.z = Math.sin(Math.PI * 4 * t) * lift * 0.13;
    });
  },

  cat(p) {
    const coat = '#243039';
    const edge = '#ffebc1';
    const inner = '#ce8e7c';
    const brass = '#ffbc44';

    p.box(0, 0.14, 0, 5.18, 0.26, 3.1, '#af9976');
    p.ball(-0.55, 1.27, -0.19, 1.08, 1.13, 0.86, coat);
    p.ball(-0.25, 1.47, 0.32, 0.69, 1.17, 0.61, edge);
    p.ball(-0.52, 0.47, 0.77, 0.29, 0.24, 0.69, coat);
    p.ball(0.08, 0.44, 0.75, 0.28, 0.22, 0.61, coat);
    p.ring(-0.29, 2.08, 0.16, 0.72, 0.105, brass, quarterTurn);
    p.part(-0.29, 2.23, 0.16, (g) => {
      g.ball(0, 0.37, 0.05, 0.89, 0.74, 0.70, coat);
      for (const x of [-0.57, 0.57]) {
        g.box(x, 0.96, 0.04, 0.46, 0.78, 0.36, coat, 0, 0, x * 0.74);
        g.box(x * 1.04, 1.01, 0.24, 0.26, 0.5, 0.06, inner, 0, 0, x * 0.74);
        g.ball(x * 0.71, 0.47, 0.67, 0.178, 0.145, 0.06, brass);
        g.ball(x * 0.71, 0.47, 0.73, 0.045, 0.115, 0.014, coat);
      }
      g.ball(0, 0.23, 0.73, 0.1, 0.073, 0.053, inner);
    }, (obj, t) => {
      obj.rotation.x = hold(t, 0.04, 0.26, 0.39, 0.56) * 0.32;
      obj.rotation.y = -hold(t, 0.44, 0.67, 0.75, 0.98) * 1.0;
    });
    p.part(-1.35, 0.55, -0.69, (g) => {
      g.rod([0, 0, 0], [-0.64, 0.42, -0.19], 0.22, coat);
      g.ball(-0.64, 0.42, -0.19, 0.23, 0.23, 0.23, coat);
      g.rod([-0.64, 0.42, -0.19], [-0.86, 1.1, -0.27], 0.19, coat);
      g.ball(-0.86, 1.1, -0.27, 0.19, 0.19, 0.19, coat);
      g.rod([-0.86, 1.1, -0.27], [-0.46, 1.37, -0.27], 0.15, edge);
      g.ball(-0.46, 1.37, -0.27, 0.15, 0.15, 0.15, edge);
    }, (obj, t) => {
      obj.rotation.z = Math.sin(t * Math.PI * 6) * Math.sin(t * Math.PI) * 0.38;
    });
    p.part(1.08, 0.35, 0.68, (g) => {
      g.ring(-0.41, 0, 0, 0.34, 0.085, brass, quarterTurn);
      g.rod([-0.08, 0, 0], [0.79, 0, 0], 0.11, brass);
      g.box(0.53, 0, 0.14, 0.16, 0.18, 0.37, brass);
      g.box(0.79, 0, 0.16, 0.17, 0.18, 0.42, brass);
    }, (obj, t) => {
      const nudged = hold(t, 0.22, 0.48, 0.8, 0.99);
      obj.position.z = 0.68 + nudged * 0.52;
      obj.rotation.y = -0.32 + nudged * 0.64;
    });
  },

  beet(p) {
    const steel = '#636966';
    const soup = '#d77998';
    const beet = '#91465d';
    const herb = '#67885e';
    const helmet = '#ede1bf';

    p.box(0.1, 0.14, 0, 7.06, 0.27, 3.06, '#62605b');
    p.box(-2.47, 1.39, 0, 0.26, 2.74, 1.77, steel);
    p.box(0.95, 0.6, 0, 0.23, 1.15, 1.79, steel);
    p.box(-0.65, 1.64, 0, 4.54, 0.28, 1.69, soup, 0, 0, -0.45);
    for (const z of [-0.82, 0.82]) {
      p.rod([-2.63, 2.91, z], [1.32, 1.0, z], 0.15, '#ad627e');
      p.rod([1.32, 1.0, z], [2.67, 0.5, z], 0.15, '#ad627e');
    }
    p.box(1.96, 0.56, 0, 1.51, 0.24, 1.69, soup, 0, 0, -0.35);
    p.ball(2.68, 0.33, 0, 0.85, 0.13, 0.96, soup);
    p.part(-2.31, 2.83, 0, (g) => {
      g.ball(0, 0.5, 0, 0.51, 0.57, 0.49, beet);
      g.ball(-0.1, 0.18, 0, 0.31, 0.37, 0.28, beet);
      g.ball(0.09, 0.95, 0, 0.52, 0.39, 0.52, helmet);
      g.box(0.15, 0.83, 0.44, 0.55, 0.17, 0.12, '#525b57', 0, 0, -0.08);
      g.rod([-0.19, 0.37, 0.35], [0.29, 0.12, 0.35], 0.096, beet);
      g.rod([0.48, 0.47, 0], [0.63, 0.69, 0], 0.107, beet);
    }, (obj, t) => {
      const slide = hold(t, 0.07, 0.51, 0.76, 0.99);
      obj.position.set(-2.31 + slide * 4.86, 2.83 - slide * 2.45 + Math.sin(slide * Math.PI) * 0.28, 0);
      obj.rotation.z = -slide * 0.81 + Math.sin(Math.PI * 2 * slide) * 0.27;
    });
    p.part(2.68, 0.43, 0, (g) => {
      for (let i = 0; i < 6; i += 1) {
        const a = i * Math.PI / 3;
        g.ball(Math.cos(a) * 0.71, 0.62 + (i % 3) * 0.31, Math.sin(a) * 0.62,
          0.16, 0.34, 0.16, soup);
      }
      g.rod([0, 1.21, 0], [-0.19, 1.98, 0], 0.045, herb);
      g.rod([-0.12, 1.61, 0], [-0.44, 1.85, 0], 0.04, herb);
      g.rod([-0.14, 1.67, 0], [0.17, 1.85, 0], 0.04, herb);
    }, (obj, t) => {
      const splash = hold(t, 0.38, 0.54, 0.59, 0.78);
      obj.scale.setScalar(Math.max(0.001, splash));
      obj.rotation.y = splash * 0.47;
    });
  },

  cinema(p) {
    const frame = '#4c5556';
    const blank = '#9b9a91';
    const popcorn = '#f2cb75';
    const tub = '#a25049';
    const paper = '#dad4c1';

    p.box(0, 0.11, 0.05, 8.08, 0.22, 6.17, '#505354');
    p.box(0, 3.1, -2.35, 7.14, 3.14, 0.37, frame);
    p.box(0, 3.1, -2.14, 6.68, 2.71, 0.09, blank);
    for (const x of [-2.84, 2.84]) {
      p.box(x, 0.96, -2.42, 0.29, 1.93, 0.61, frame);
    }
    const paints = ['#6c807f', '#646c83', '#87685e'];
    for (const [i, x] of [-2.65, 0, 2.65].entries()) {
      p.box(x, 0.54, 1.14, 1.81, 0.54, 2.67, paints[i]);
      p.box(x, 0.98, 1.25, 1.49, 0.54, 1.37, frame);
      p.box(x, 1.01, 1.95, 1.23, 0.34, 0.07, '#8a9b9b');
      p.box(x, 0.33, 1.14, 1.97, 0.22, 1.73, '#2b3030');
      p.box(x, 0.59, 2.49, 1.46, 0.105, 0.042, '#9b554f');
    }
    p.cyl(0, 1.93, 1.26, 0.88, 0.65, 1.46, tub);
    for (let i = 0; i < 6; i += 1) {
      const a = i * Math.PI / 3;
      const x = Math.cos(a);
      const z = Math.sin(a);
      p.rod([x * 0.665, 1.22, 1.26 + z * 0.665], [x * 0.891, 2.64, 1.26 + z * 0.891], 0.078, paper);
    }
    p.ball(0, 2.68, 1.26, 0.9, 0.28, 0.88, popcorn);
    p.ball(-0.49, 2.88, 1.26, 0.41, 0.39, 0.42, popcorn);
    p.ball(0.09, 2.99, 1.02, 0.47, 0.46, 0.43, popcorn);
    p.ball(0.56, 2.85, 1.42, 0.36, 0.37, 0.36, popcorn);
    p.part(0, 3.1, -2.07, (g) => {
      g.box(0, 0, 0, 6.6, 2.61, 0.045, '#e5cda4');
    }, (obj, t) => {
      const screen = hold(t, 0.04, 0.16, 0.86, 0.97);
      obj.scale.setScalar(Math.max(0.001, screen));
    });
    for (const [i, x] of [-1.22, 0, 1.22].entries()) {
      p.part(x, 3.1, -2.0, (g) => {
        g.cyl(0, 0, 0, 0.29, 0.29, 0.048, frame, quarterTurn);
      }, (obj, t) => {
        const light = hold(t, 0.12 + i * 0.04, 0.25 + i * 0.04, 0.74 - i * 0.14, 0.84 - i * 0.14);
        obj.scale.setScalar(Math.max(0.001, light));
      });
    }
  },

  love(p) {
    const edging = '#746f67';
    const ground = '#58674e';
    const leaves = '#76936b';
    const cream = '#ded5ad';
    const rose = '#da765d';

    p.ball(0, 0.15, 0, 3.66, 0.17, 2.68, edging);
    p.ball(0, 0.27, 0, 3.44, 0.2, 2.47, ground);
    p.ball(-2.73, 0.21, 1.96, 0.77, 0.19, 0.7, edging);
    p.ball(-2.72, 0.28, 1.9, 0.63, 0.19, 0.55, ground);
    for (const [i, x] of [-1.46, 0, 1.46].entries()) {
      p.ball(x, 0.49, -0.09, 0.45, 0.21, 0.43, leaves);
      p.part(x, 0.57, -0.09, (g) => {
        g.ball(0, 0, 0, 0.36, 0.24, 0.35, cream);
      }, (obj, t) => {
        const dot = hold(t, 0.06 + i * 0.13, 0.18 + i * 0.13, 0.48, 0.63);
        obj.position.y = 0.57 + dot * 0.36;
        const resting = 1 - ease(t, 0.47, 0.64) + ease(t, 0.88, 1);
        obj.scale.setScalar(Math.max(0.001, resting + dot * 0.48));
      });
    }
    p.part(0, 0.54, 0, (g) => {
      for (const [x, z, radius] of [
        [-1.08, -0.77, 0.77], [1.08, -0.77, 0.77],
        [-1.16, -0.12, 0.73], [1.16, -0.12, 0.73],
        [-0.52, 0.25, 0.66], [0.52, 0.25, 0.66], [0, 0.79, 0.7], [0, 1.44, 0.46],
      ]) {
        g.ball(x, 0.15, z, radius, radius * 0.49, radius, rose);
        g.ball(x, 0.34, z, radius * 0.25, 0.11, radius * 0.25, '#e3b68d');
      }
    }, (obj, t) => {
      const bloom = hold(t, 0.47, 0.66, 0.82, 0.98);
      obj.scale.setScalar(Math.max(0.001, bloom));
    });
  },

  portal(p) {
    const rim = '#526363';
    const glass = '#2c4144';
    const lip = '#80908b';
    const yellow = '#f1bd42';

    p.box(0, 0.25, 0, 4.72, 0.5, 2.21, '#676a63');
    p.box(0, 0.59, 0, 2.45, 0.5, 0.55, '#4e5350');
    p.cyl(0, 2.83, 0, 2.08, 2.08, 0.46, glass, quarterTurn);
    p.ring(0, 2.83, 0.03, 2.06, 0.21, rim);
    p.ring(0, 2.83, 0.27, 1.92, 0.065, lip);
    p.part(0.17, 2.56, 0.45, (g) => {
      g.ball(0, 0.51, 0, 1.34, 0.57, 1.34, yellow);
      g.ring(0, 0.49, 0, 1.32, 0.055, '#ba893d', quarterTurn);
      for (let i = 0; i < 8; i += 1) {
        const a = i * Math.PI / 4;
        g.rod([0, 0.98, 0], [Math.cos(a) * 1.31, 0.54, Math.sin(a) * 1.31], 0.035, '#bc903d');
      }
      g.rod([0, 0.7, 0], [0, -0.95, 0], 0.069, '#555b54');
      g.rod([0, -0.95, 0], [0.18, -1.13, 0], 0.085, '#555b54');
      g.rod([0.18, -1.13, 0], [0.36, -1.06, 0], 0.085, '#555b54');
    }, (obj, t) => {
      const emerged = hold(t, 0.03, 0.38, 0.75, 0.98);
      obj.position.z = 0.45 + emerged * 1.18;
      obj.rotation.z = -0.47 + emerged * 0.61;
      obj.rotation.y = Math.sin(t * Math.PI * 5) * emerged * 0.49;
    });
    for (let i = 0; i < 4; i += 1) {
      p.part(-0.9 + i * 0.55, 2.66, 1.42, (g) => {
        g.ball(0, 0, 0, 0.115, 0.27, 0.116, '#9eb6b4');
      }, (obj, t) => {
        const fall = ease(t, 0.46 + i * 0.04, 0.7 + i * 0.04);
        const shown = hold(t, 0.44 + i * 0.04, 0.5 + i * 0.04, 0.65 + i * 0.04, 0.72 + i * 0.04);
        const reset = ease(t, 0.86 + i * 0.01, 0.99);
        obj.position.y = 2.66 - (fall - reset) * 1.77;
        obj.scale.setScalar(Math.max(0.001, shown));
      });
    }
  },

  film(p) {
    const slate = '#343b3c';
    const ivory = '#d9d7c6';
    const ochre = '#dba965';

    p.box(0, 0.16, 0.06, 5.93, 0.32, 2.57, '#79756c');
    p.rod([-2.15, 0.3, -1], [-2.15, 2.99, 0], 0.12, '#696b61');
    p.rod([2.15, 0.3, -1], [2.15, 2.99, 0], 0.12, '#696b61');
    p.box(0, 1.74, 0, 5.3, 2.84, 0.45, slate);
    p.box(0, 2.82, 0.25, 5.3, 0.53, 0.1, '#252f31');
    for (const x of [-1.98, -0.98, 0.02, 1.02, 2.02]) {
      p.box(x, 2.82, 0.315, 0.4, 0.59, 0.065, ivory, 0, 0, 0.36);
    }
    p.box(0, 1.38, 0.25, 4.67, 0.043, 0.041, ivory);
    p.box(-0.38, 1.03, 0.25, 0.043, 0.69, 0.041, ivory);
    p.box(1.34, 1.03, 0.25, 0.043, 0.69, 0.041, ivory);
    p.text('TAKE 07', 0, 1.96, 0.26, 4.33, 0.73, ochre);
    p.part(-2.45, 3.1, 0, (g) => {
      g.box(2.49, 0.24, 0, 5.34, 0.49, 0.48, slate);
      for (const x of [0.47, 1.47, 2.47, 3.47, 4.47]) {
        g.box(x, 0.25, 0.263, 0.38, 0.49, 0.065, ivory, 0, 0, -0.39);
      }
      g.ball(0.01, 0.07, 0.3, 0.17, 0.17, 0.066, ochre);
    }, (obj, t) => {
      const lift = hold(t, 0.02, 0.33, 0.38, 0.46);
      const reset = ease(t, 0.64, 0.98);
      const open = 1 - ease(t, 0.39, 0.46) + reset;
      obj.rotation.z = 0.22 * open + 0.18 * lift
        + Math.sin(Math.PI * 12 * (t - 0.46)) * hold(t, 0.46, 0.49, 0.53, 0.62) * 0.06;
    });
  },
};
