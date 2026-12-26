#!/bin/bash
# sfx.sh - all sounds synthesised with ffmpeg, timed to anim.py
cd "$(dirname "$0")"; F="ffmpeg -y -v error"
n(){ echo "anoisesrc=c=$1:r=48000:d=$2:seed=$3:a=1"; }
ms(){ awk "BEGIN{printf \"%d\",$1*1000}"; }
$F -filter_complex "
$(n pink 8 1),highpass=f=500,lowpass=f=6500,volume=0.10,tremolo=f=0.4:d=0.15[r1];
$(n brown 8 2),lowpass=f=320,volume=0.16[r2];
$(n white 8 3),highpass=f=2500,lowpass=f=7000,agate=threshold=0.9:ratio=9:attack=0.1:release=9,volume=0.05[r3];
$(n pink 1.3 4),bandpass=f=420:width_type=h:w=500,afade=t=in:d=0.45:curve=qsin,afade=t=out:st=0.45:d=0.85,volume=0.5[w0];
$(n pink 0.5 5),bandpass=f=1100:width_type=h:w=1300,afade=t=in:d=0.2:curve=squ,afade=t=out:st=0.2:d=0.28:curve=squ,volume=1.3,adelay=$(ms 3.36):all=1[w1];
$(n pink 0.5 6),bandpass=f=1300:width_type=h:w=1500,afade=t=in:d=0.17:curve=squ,afade=t=out:st=0.17:d=0.3:curve=squ,volume=1.2,adelay=$(ms 5.80):all=1[w2];
aevalsrc='.30*sin(2*PI*(320*t+900*t*t))*exp(-9*t)*min(1,t*200)':s=48000:d=0.4,adelay=$(ms 2.0):all=1[pop];
aevalsrc='(.5*random(0)-.25+.22*sin(2*PI*(410+25*sin(55*t))*t)+.12*sin(2*PI*930*t))*(.55+.45*sin(2*PI*46*t))*sin(PI*min(1,t/.2))':s=48000:d=0.2,bandpass=f=900:width_type=h:w=1500,volume=0.8,asplit=3[a][b][c];
[a]adelay=$(ms 4.53):all=1[s1];[b]adelay=$(ms 4.90):all=1[s2];[c]volume=1.2,adelay=$(ms 5.29):all=1[s3];
aevalsrc='(.30*sin(2*PI*1180*t)+.22*sin(2*PI*1870*t)+.14*sin(2*PI*2950*t))*exp(-22*t)+.5*sin(2*PI*150*t)*exp(-35*t)':s=48000:d=0.4,asplit=2[k][l];
[k]adelay=$(ms 5.82):all=1[k1];[l]volume=0.45,adelay=$(ms 6.0):all=1[k2];
$(n white 1.0 7),lowpass=f=3800,highpass=f=250,afade=t=in:d=0.012,afade=t=out:st=0.03:d=0.85:curve=cub,volume=0.95,adelay=$(ms 6.02):all=1[p1];
$(n brown 0.5 8),lowpass=f=500,afade=t=in:d=0.01,afade=t=out:st=0.04:d=0.4,volume=2.2,adelay=$(ms 6.02):all=1[p2];
aevalsrc='.20*sin(2*PI*(520*t+1500*t*t))*exp(-26*t)*min(1,t*300)':s=48000:d=0.2,asplit=4[d1][d2][d3][d4];
[d1]adelay=$(ms 6.55):all=1[e1];[d2]volume=0.8,adelay=$(ms 6.78):all=1[e2];[d3]adelay=$(ms 6.95):all=1[e3];[d4]volume=0.6,adelay=$(ms 7.35):all=1[e4];
[r1][r2][r3][w0][w1][w2][pop][s1][s2][s3][k1][k2][p1][p2][e1][e2][e3][e4]amix=inputs=18:normalize=0:duration=longest,apad,atrim=0:8,afade=t=in:d=0.08,afade=t=out:st=7.6:d=0.4,alimiter=limit=0.85,aformat=channel_layouts=stereo[o]" -map "[o]" -ar 48000 sfx.wav
