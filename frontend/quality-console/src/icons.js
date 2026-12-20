const paths={
 overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 queue:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
 cases:'M21 21l-5-5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M7 11h2l1-3 2 5 1-2h1',
 drift:'M2 12h5l3-9 4 18 3-9h5',
 models:'M4 3v17h17M8 15v-4m5 4V6m5 9V9',
 data:'M3 6a9 3.5 0 0 0 18 0 9 3.5 0 1 0-18 0v12a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0',
 guide:'M12 22a10 10 0 1 1 0-20 10 10 0 1 1 0 20M9 9a3 3 0 1 1 4.6 2.5Q12 12.5 12 14M12 17v.2',
 panel:'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16',
 search:'M21 21l-5.4-5.4M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
 moon:'M21 13a9 9 0 0 1-10-10A9.2 9.2 0 1 0 21 13Z',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
 bell:'M3 17h18l-2-3v-4a7 7 0 0 0-14 0v4zM10 21q2 2 4 0',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M8 3v4m8-4v4M3 10h18',
 export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 flag:'M5 21V4q4-2 8 0t7 0v10q-3 2-7 0t-8 0',
 target:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 12h.1',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5m0-9v.4',
 down:'M6 9l6 6 6-6',right:'M9 6l6 6-6 6',close:'M6 6l12 12M18 6 6 18',
 check:'M4 12l5 5L20 6',reset:'M20 10a8.2 8.2 0 1 0-1 7M20 4v6h-6',
 stack:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 alert:'M10.3 4q1.7-3 3.4 0l8 14q1 2-1 2H3q-2 0-1-2zM12 9v4m0 3v.2'
}
export const icon=(name,size=19)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
