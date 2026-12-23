import {N,type World} from '../world'
export function generate(w:World,rand:(w:World)=>number){
    w.height = Array(N * N).fill(0);
    for (const scale of [16, 8, 4, 2]) {
        const m = N / scale + 1, noise = Array.from({ length: m * m }, () => rand(w) - .5);
        w.height = w.height.map((h, p) => {
            const x = p % N / scale, y = Math.floor(p / N) / scale, i = Math.floor(x) + m * Math.floor(y);
            const mix = (j: number) => noise[j] + (noise[j + 1] - noise[j]) * (x % 1);
            return h + (mix(i) + (mix(i + m) - mix(i)) * (y % 1)) * Math.sqrt(scale);
        });
    }
    const mean = w.height.reduce((a, b) => a + b) / N / N;
    w.height = w.height.map((h, p) => h - mean + 1.7 - Math.hypot(p % N - 16, Math.floor(p / N) - 16) * .135);
}
export function within(x:number,z:number,cx:number,cz:number,altitude:number){
 return Math.hypot(x-cx,z-cz)<22+Math.abs(altitude)*2
}
