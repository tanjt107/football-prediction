const maxGoals = 12;

if (projScore1 === null || projScore2 === null || handicap === null) {
    return [null, null, null];
}

const homeExp = Math.max(projScore1, 1e-6);
const awayExp = Math.max(projScore2, 1e-6);
const rawRho = typeof rho === 'number' && !isNaN(rho) ? rho : 0.0;

const upper = Math.min(1.0 / (homeExp * awayExp), 1.0) - 1e-6;
const lower = Math.max(-1.0 / homeExp, -1.0 / awayExp) + 1e-6;
const effRho = lower < upper ? Math.max(lower, Math.min(upper, rawRho)) : 0.0;

function tau(i, j) {
    if (i === 0 && j === 0) return Math.max(1.0 - homeExp * awayExp * effRho, 1e-6);
    if (i === 0 && j === 1) return Math.max(1.0 + homeExp * effRho, 1e-6);
    if (i === 1 && j === 0) return Math.max(1.0 + awayExp * effRho, 1e-6);
    if (i === 1 && j === 1) return Math.max(1.0 - effRho, 1e-6);
    return 1.0;
}

const handicaps = String(handicap).split('/').map(function(x) {
    return parseFloat(x);
});

const prob1 = new Array(maxGoals + 1).fill(0);
const prob2 = new Array(maxGoals + 1).fill(0);

let p1 = Math.exp(-homeExp);
let p2 = Math.exp(-awayExp);
prob1[0] = p1;
prob2[0] = p2;

for (let i = 1; i < maxGoals; i++) {
    p1 = (p1 * homeExp) / i;
    p2 = (p2 * awayExp) / i;
    prob1[i] = p1;
    prob2[i] = p2;
}

prob1[maxGoals] = Math.max(0, 1 - prob1.reduce(function(a, b) { return a + b; }, 0));
prob2[maxGoals] = Math.max(0, 1 - prob2.reduce(function(a, b) { return a + b; }, 0));

const joint = [];
let totalMass = 0;
for (let i = 0; i <= maxGoals; i++) {
    const row = new Array(maxGoals + 1);
    for (let j = 0; j <= maxGoals; j++) {
        const p = prob1[i] * prob2[j] * tau(i, j);
        row[j] = p;
        totalMass += p;
    }
    joint.push(row);
}

let probWin1 = 0;
let probDraw = 0;
let probWin2 = 0;

for (let h of handicaps) {
    for (let i = 0; i <= maxGoals; i++) {
        for (let j = 0; j <= maxGoals; j++) {
            const p = joint[i][j] / totalMass;
            const totalScore1 = i + h;
            if (totalScore1 > j + 1e-9) {
                probWin1 += p;
            } else if (totalScore1 < j - 1e-9) {
                probWin2 += p;
            } else {
                probDraw += p;
            }
        }
    }
}

const handicapCount = handicaps.length;
return [
    probWin1 / handicapCount,
    probDraw / handicapCount,
    probWin2 / handicapCount,
];
