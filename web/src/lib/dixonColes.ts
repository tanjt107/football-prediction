const LOG_RATE_MIN = -3.0;
const LOG_RATE_MAX = 2.5;

export function expectedGoals(
  avgGoal: number,
  homeAdv: number,
  hOff: number,
  hDef: number,
  aOff: number,
  aDef: number,
  isNeutral: boolean
): [number, number] {
  const ha = isNeutral ? 0 : homeAdv;
  return [
    Math.exp(Math.max(LOG_RATE_MIN, Math.min(LOG_RATE_MAX, avgGoal + ha + hOff + aDef))),
    Math.exp(Math.max(LOG_RATE_MIN, Math.min(LOG_RATE_MAX, avgGoal - ha + aOff + hDef))),
  ];
}

function poissonPmfs(lam: number, maxGoals: number): number[] {
  const rate = Math.max(lam, 1e-6);
  const out = new Array<number>(maxGoals + 1);
  out[0] = Math.exp(-rate);
  let sum = out[0];
  for (let k = 1; k < maxGoals; k++) {
    out[k] = (out[k - 1] * rate) / k;
    sum += out[k];
  }
  out[maxGoals] = Math.max(0, 1 - sum);
  return out;
}

export function simulateMatchup(homeExp: number, awayExp: number, rho: number, maxGoals = 12) {
  const h = Math.max(homeExp, 1e-6);
  const a = Math.max(awayExp, 1e-6);
  const upper = Math.min(1 / (h * a), 1) - 1e-6;
  const lower = Math.max(-1 / h, -1 / a) + 1e-6;
  const effRho = lower < upper ? Math.max(lower, Math.min(upper, rho)) : 0;

  const hp = poissonPmfs(h, maxGoals);
  const ap = poissonPmfs(a, maxGoals);
  const grid: number[][] = Array.from({ length: maxGoals + 1 }, (_, i) =>
    Array.from({ length: maxGoals + 1 }, (_, j) => hp[i] * ap[j])
  );

  grid[0][0] *= Math.max(1 - h * a * effRho, 1e-6);
  grid[0][1] *= Math.max(1 + h * effRho, 1e-6);
  grid[1][0] *= Math.max(1 + a * effRho, 1e-6);
  grid[1][1] *= Math.max(1 - effRho, 1e-6);

  let total = 0;
  for (let i = 0; i <= maxGoals; i++) for (let j = 0; j <= maxGoals; j++) total += grid[i][j];

  let probHome = 0, probDraw = 0, probAway = 0, over25 = 0, btts = 0;
  for (let i = 0; i <= maxGoals; i++) {
    for (let j = 0; j <= maxGoals; j++) {
      const p = total > 0 ? grid[i][j] / total : 0;
      grid[i][j] = p;
      if (i > j) probHome += p;
      else if (i === j) probDraw += p;
      else probAway += p;
      if (i + j >= 3) over25 += p;
      if (i >= 1 && j >= 1) btts += p;
    }
  }
  return { probHome, probDraw, probAway, over25, btts, grid: grid.slice(0, 6).map((row) => row.slice(0, 6)) };
}
