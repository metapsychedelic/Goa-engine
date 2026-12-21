"""Render de referencia reproducible para demos Minimal (no usa patches externos).
Ejecutar: python -m herramientas.render_demos_darkprog archivo.mid [otro.mid]
Requiere numpy, scipy y ffmpeg. Demos de 240 compases.
"""
from pathlib import Path
import numpy as np
from scipy.signal import butter,sosfilt
import subprocess,sys,unicodedata,json
from herramientas.biblioteca_midi import leer_midi
SR=32000
TAU=2*np.pi
def render(path):
    ppq,tracks=leer_midi(path)
    bpm=next(x['tempo'] for x in tracks if x['tempo'])
    tick=60/bpm/ppq
    length=round((240*4*60/bpm+4)*SR)
    mix=np.zeros((length,2),np.float32)
    rng=np.random.default_rng(3421)
    proyecto=path.with_suffix(".json")
    zen=proyecto.is_file() and json.loads(proyecto.read_text()).get("datos",{}).get("estilo")=="zenon"
    def place(sig,t,amp,pan):
        i=round(t*SR); n=min(len(sig),length-i)
        if n<=0:return
        mix[i:i+n,0]+=sig[:n]*amp*np.sqrt((1-pan)/2)
        mix[i:i+n,1]+=sig[:n]*amp*np.sqrt((1+pan)/2)
    def noise(t,lo,hi):
        return sosfilt(butter(2,(lo,hi),btype="bandpass",fs=SR,output="sos"),rng.normal(0,1,len(t)))
    for track in tracks:
        name=''.join(c for c in unicodedata.normalize('NFKD',track['nombre'].lower()) if not unicodedata.combining(c))
        for a,b,n,v,ch in track['notas']:
            dur=(b-a)*tick; start=a*tick; f=440*2**((n-69)/12)
            if ch==9:
                if n==36:
                    t=np.arange(round(.27*SR))/SR
                    phase=TAU*(48*t+102*.028*(1-np.exp(-t/.028)))
                    sig=np.sin(phase)*np.exp(-t/.078)+.12*np.sin(2*phase)*np.exp(-t/.024)
                    sig*=np.minimum(t/.001,1); amp=.68; pan=0
                elif n==38:
                    t=np.arange(round(.15*SR))/SR
                    sig=(noise(t,650,10000)*.7+.30*np.sin(TAU*175*t))*np.exp(-t/.034)
                    amp=.16; pan=.03
                else:
                    t=np.arange(round((.18 if n==46 else .065)*SR))/SR
                    if n==46:  # capa: percusión híbrida, no otro hat idéntico
                        freq=510 if zen else 365
                        ph=TAU*(freq*t+200*.012*(1-np.exp(-t/.012)))
                        sig=(.64*np.sin(ph+1.6*np.exp(-t/.035)*np.sin(ph*2.7))+.35*noise(t,1800,10500))*np.exp(-t/.045)
                        amp=.15; pan=.32
                    else:
                        sig=noise(t,5200,14500)*np.exp(-t/.018)
                        amp=.12; pan=-.24
                place(sig,start,amp*(v/105)**1.4,pan)
                if n==46: place(sig,start+60/bpm*.75,amp*(v/105)**1.4*.18,-pan)
                continue
            bass='bajo' in name
            texture='textura' in name
            fx=name=='fx'
            pad='pad' in name or texture
            eco='respuesta' in name or 'fx' in name
            lead='lead' in name
            acid='acido' in name
            pulse='pulso' in name
            spiral='espiral' in name
            attack=.002 if bass else .35 if texture else .09 if pad else min(.5,dur*.7) if fx and dur>.3 else .006
            release=.014 if bass else 1.6 if texture else .75 if pad else .55 if fx else .15 if eco else .065
            t=np.arange(max(1,round((dur+release)*SR)))/SR
            env=np.minimum(t/attack,1)*np.maximum(0,1-(t-dur).clip(0)/release)**2
            phase=TAU*f*t
            if bass:
                sig=np.sin(phase)+.28*np.sin(2*phase)+.17*np.sin(3*phase)+.08*np.sin(5*phase)
                amp=.38; pan=0; sig*=.66+.34*np.exp(-t/.045)
            elif texture:
                # Nube tonal en movimiento: FM lenta, un poco de aire filtrado.
                mod=.6+.35*np.sin(TAU*.19*t)
                sig=(np.sin(phase+mod*np.sin(phase*.5))+.45*np.sin(phase*1.004+np.sin(TAU*.3*t))+.23*np.sin(phase*2.003)+.08*noise(t,900,6500))/1.7
                amp=.10; pan=.36
            elif pad:
                sig=(np.sin(phase)+.5*np.sin(phase*1.003)+.18*np.sin(2*phase+1.2*np.sin(TAU*.19*t)))/1.7
                amp=.085; pan=-.27
            elif fx and dur>.3:
                # Un enlace sostenido activa ruido ascendente + movimiento espectral.
                x=np.clip(t/max(dur,.01),0,1)
                sig=(noise(t,400,10500)*(.08+.6*x)+.42*np.sin(phase+(.3+3*x)*np.sin(phase*1.5)))*(.25+.75*x)
                amp=.18; pan=-.1
            elif fx:
                sig=np.sin(phase+3.2*np.exp(-t/.08)*np.sin(phase*2.67))+.18*noise(t,1200,10000)
                amp=.14; pan=.37
            elif acid:
                sig=(np.sin(phase+2.1*np.exp(-t/.07)*np.sin(2*phase))+.25*np.sin(phase*2))*.8
                amp=.12; pan=-.21
            elif lead:
                sig=np.sin(phase+(.95+1.6*np.exp(-t/.04))*np.sin(phase*2))+.22*np.sin(phase*1.005)
                amp=.155; pan=.10
            elif pulse:
                sig=np.sin(phase+.65*np.exp(-t/.05)*np.sin(2*phase));amp=.10;pan=.13
            elif spiral:
                sig=np.sin(phase+1.2*np.exp(-t/.04)*np.sin(phase*3));amp=.055;pan=-.42
            elif eco:
                sig=np.sin(phase+1.4*np.exp(-t/.09)*np.sin(phase*2));amp=.095;pan=.35
            else:
                sig=np.sin(phase+1.6*np.exp(-t/.055)*np.sin(phase*2))+.18*np.sin(phase*3)
                amp=.115;pan=-.27 if 'contra' in name else .23
            sig*=env
            amp*=v/100
            place(sig,start,amp,pan)
            if not bass:
                # Delay ping-pong a corchea con puntillo; feedback filtrado,
                # más profundo en efectos y fondo que en el pulso central.
                delay=60/bpm*.75
                feedback=.57 if fx or texture or spiral else .46 if lead or eco else .33 if not pulse else .19
                wet=sosfilt(butter(2,(250,6500),btype="bandpass",fs=SR,output="sos"),sig)
                for j in range(1,7):
                    place(wet,start+delay*j,amp*feedback**j,(-1)**j*.73)
                if fx or texture or pad or eco:
                    for j,dt in enumerate((.037,.061,.089,.143,.211,.317)):
                        place(wet,start+dt,amp*.14*.80**j,(-1)**j*.7)
    # Peak headroom with soft saturation, no hard clipping.
    mix=np.tanh(mix*1.28)
    mix*=.94/max(.94,np.max(np.abs(mix)))
    fade=round(SR*.6);mix[-fade:]*=np.linspace(1,0,fade)[:,None]
    out=path.with_suffix('.mp3')
    subprocess.run(['ffmpeg','-y','-v','error','-f','f32le','-ar',str(SR),'-ac','2','-i','pipe:0','-c:a','libmp3lame','-b:a','192k',str(out)],input=mix.tobytes(),check=True)
    print(out,round(length/SR,2),float(np.max(np.abs(mix))),flush=True)
if __name__=="__main__":
    for p in map(Path,sys.argv[1:]): render(p)
