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
    Math.max(1e-4, Math.min(10, Math.exp(avgGoal + ha + hOff + aDef))),
    Math.max(1e-4, Math.min(10, Math.exp(avgGoal - ha + aOff + hDef))),
  ];
}

function poissonPmfs(lam: number, maxGoals: number): number[] {
  const out = new Array<number>(maxGoals + 1);
  out[0] = Math.exp(-lam);
  for (let k = 1; k <= maxGoals; k++) out[k] = (out[k - 1] * lam) / k;
  return out;
}

export function simulateMatchup(homeExp: number, awayExp: number, rho: number, maxGoals = 12) {
  const hp = poissonPmfs(homeExp, maxGoals);
  const ap = poissonPmfs(awayExp, maxGoals);
  const grid: number[][] = Array.from({ length: maxGoals + 1 }, (_, i) =>
    Array.from({ length: maxGoals + 1 }, (_, j) => hp[i] * ap[j])
  );

  grid[0][0] *= Math.max(0, 1 - homeExp * awayExp * rho);
  grid[1][0] *= Math.max(0, 1 + awayExp * rho);
  grid[0][1] *= Math.max(0, 1 + homeExp * rho);
  grid[1][1] *= Math.max(0, 1 - rho);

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
