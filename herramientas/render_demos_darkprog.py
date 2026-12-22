"""Paleta de referencia original Minimal, ambiente tonal limpio. No requiere samples ni patches.
Ejecutar: python -m herramientas.render_demos_darkprog archivo.mid [...]
NumPy, SciPy, FFmpeg; lee el proyecto JSON compañero para largo y carácter.
"""
from pathlib import Path
import json
import hashlib
import subprocess
import sys
import unicodedata
import numpy as np
from scipy.signal import butter, sosfilt
from herramientas.biblioteca_midi import leer_midi

SR=32000
TAU=2*np.pi

def plegar(f,lo,hi):
    while f>hi: f*=.5
    while f<lo: f*=2
    return f

def analogico(phase,f,cutoff,res=0.0,pulse=False):
    """Oscilador aditivo limitado en banda, filtro resonante móvil suave.
    Armónicos enteros (no campanas FM ni aliasing)."""
    sig=np.zeros_like(phase)
    for k in range(1,min(24,int(SR*.44/f))+1):
        if pulse and k%2==0: continue
        z=k*f/np.maximum(cutoff,60)
        w=1/(1+z**4)+res*np.exp(-((z-1)/.32)**2)
        sig+=np.sin(k*phase)*w/k
    return np.tanh(sig*1.2)

def tiempos_delay(bpm,division,numero=4):
    """Instantes musicales de las repeticiones, sin desplazamiento por panorama."""
    return tuple(60/bpm*division*j for j in range(1,numero+1))

def render(path,dry=False,gestos=False,pad_afinado=True,nivel_fijo=False,midi_exacto=False):
    ppq,tracks=leer_midi(path)
    bpm=next(x["tempo"] for x in tracks if x["tempo"])
    tick=60/bpm/ppq
    proyecto=path.with_suffix(".json")
    opts=json.loads(proyecto.read_text()).get("datos",{}) if proyecto.is_file() else {}
    zen=opts.get("estilo")=="zenon"
    compases=opts.get("compases",max(1,round(max((b for tr in tracks for a,b,n,v,ch in tr["notas"]),default=0)/(4*ppq))))
    length=round((compases*4*60/bpm+5)*SR)
    mix=np.zeros((length,2),np.float32)
    rng=np.random.default_rng(3421)
    def place(sig,t,amp,pan=0):
        i=round(t*SR); n=min(len(sig),length-i)
        if n<=0:return
        mix[i:i+n,0]+=sig[:n]*amp*np.sqrt((1-pan)/2)
        mix[i:i+n,1]+=sig[:n]*amp*np.sqrt((1+pan)/2)
    def bp(sig,lo,hi):
        return sosfilt(butter(2,(lo,hi),btype="bandpass",fs=SR,output="sos"),sig)
    def noise(t,lo,hi):
        return bp(rng.normal(0,1,len(t)),lo,hi)
    def wet(sig,start,amp,pan,feedback,diffuse=False,division=.75):
        if dry: return
        filtered=bp(sig,220,5200)
        for j,dt in enumerate(tiempos_delay(bpm,division),1):
            # Ping-pong en tiempo exacto; el panorama no desplaza el ataque.
            place(filtered,start+dt,amp*feedback**j,(-1)**j*.91)
        if diffuse:
            for j,dt in enumerate((.029,.047,.072,.123,.181,.257,.389,.537,.719)):
                place(filtered,start+dt,amp*.22*.83**j,(-1)**j*.83)
    for track in tracks:
        name="".join(c for c in unicodedata.normalize("NFKD",track["nombre"].lower()) if not unicodedata.combining(c))
        # Cada pista tiene su propia semilla: un cambio de duración del pad
        # no altera el ruido de percusiones o sintetizadores de otras pistas.
        rng=np.random.default_rng(int.from_bytes(hashlib.sha256(name.encode()).digest()[:8],"big"))
        # Una sola transposición por pista de bajo; nunca plegar cada
        # nota por separado (un bajo G# grave no debe bajar a 26 Hz).
        pitches=[n for a,b,n,v,ch in track["notas"]]
        factor_bajo=.5 if not midi_exacto and pitches and np.median(pitches)>=36 else 1.
        for a,b,n,v,ch in track["notas"]:
            dur=(b-a)*tick; start=a*tick; f=440*2**((n-69)/12)
            if ch==9:
                if n==36:
                    t=np.arange(round(.26*SR))/SR
                    phase=TAU*(46*t+155*.013*(1-np.exp(-t/.013)))
                    sig=(np.sin(phase)*np.exp(-t/.075)+.12*np.sin(2*phase)*np.exp(-t/.02))*np.minimum(t/.001,1)
                    amp=.60; pan=0
                elif n==38:
                    t=np.arange(round(.145*SR))/SR
                    sig=(noise(t,900,9500)*.7+.25*np.sin(TAU*(155*t+35*.012*(1-np.exp(-t/.012)))))*np.exp(-t/.03)
                    amp=.17; pan=.03
                elif n in (45,75,76,82):
                    if n==82:
                        t=np.arange(round(.10*SR))/SR
                        sig=noise(t,2800,9800)*np.exp(-t/.027)
                        amp=.19;pan=.46
                    else:
                        t=np.arange(round((.19 if n==45 else .09)*SR))/SR
                        f0={45:112,75:840,76:560}[n]*rng.uniform(.94,1.06)
                        ph=TAU*(f0*t+f0*.27*.016*(1-np.exp(-t/.016)))
                        sig=(.8*np.sin(ph)+.17*np.sin(1.61*ph)*np.exp(-t/.02))*np.exp(-t/(.048 if n==45 else .016))
                        amp=.21 if n==45 else .17;pan=.30 if n!=76 else -.38
                elif n==46:
                    t=np.arange(round(.19*SR))/SR
                    f0=(220 if zen else 165)*rng.uniform(.92,1.08)
                    ph=TAU*(f0*t+135*.016*(1-np.exp(-t/.016)))
                    sig=(.57*np.sin(ph)*np.exp(-t/.043)+.15*np.sin(1.51*ph)*np.exp(-t/.018)+.38*noise(t,900,3900)*np.exp(-t/.024))
                    amp=.21; pan=.38 if int(a)%3 else -.35
                else:
                    t=np.arange(round(.07*SR))/SR
                    sig=noise(t,4300,13300)*np.exp(-t/.019)
                    amp=.24;pan=-.33
                amp*= (v/105)**1.4
                place(sig,start,amp,pan)
                continue
            bass="bajo" in name
            texture="textura" in name
            fx=name=="fx"
            pad="pad" in name and not texture
            eco="respuesta" in name
            lead="lead" in name
            arp="arpegio" in name
            acid="acido" in name
            pulse="pulso" in name
            spiral="espiral" in name
            frac=(a/(ppq*4))%8/8
            attack=.004 if bass else .6 if texture else .22 if pad else min(.4,dur*.5) if fx and dur>.35 else .008
            release=.014 if bass else 1.8 if texture else 1.1 if pad else .5 if fx else .18 if eco else (.16 if zen else .09) if arp else .07
            if gestos and not (bass or texture or pad or fx):
                # La envolvente convierte el gesto MIDI en una función sonora.
                attack=.013 if lead else .003 if acid else .006
                release=.14 if lead else .055 if acid else .13 if arp else release
            t=np.arange(max(1,round((dur+release)*SR)))/SR
            env=np.minimum(t/attack,1)*np.maximum(0,1-(t-dur).clip(0)/release)**2
            if bass:
                f=f*factor_bajo; phase=TAU*f*t
                cutoff=(135+330*np.exp(-t/.09)) if zen else (95+230*np.exp(-t/.035))
                sig=(.66*np.sin(phase)+(.42 if zen else .62)*np.sin(2*phase)+(.53 if zen else .34)*analogico(phase,f,cutoff,.06))
                sig*=.78+.22*np.exp(-t/.04);amp=.43;pan=0
            elif texture or pad:
                if not pad_afinado: f=plegar(f,110,280)
                phase=TAU*f*t
                # Capa tonal orgánica: deriva lenta, sin ruido ni brillantez metálica.
                # Las llamadas noise con ganancia cero conservan el avance del RNG.
                slow=.5+.5*np.sin(TAU*(.17 if zen else .11)*t+frac*TAU)
                cloud=analogico(phase if pad_afinado else phase+.30*np.sin(TAU*.21*t),f,420+720*slow,.08)
                air=noise(t,260,2600)*(.25+.75*slow)
                sig=.57*cloud+.18*np.sin(phase if pad_afinado else phase*1.006)+0.0*air
                if pad_afinado:
                    # Movimiento de amplitud/filtro, sin batidos de afinación
                    # ni plegar distintas voces a la misma octava.
                    sig*=.78+.22*slow
                amp=.14 if texture else .15;pan=.5 if texture else -.38
            elif fx and dur>.35:
                # Enlace tonal de densidad/filtro, sin riser de ruido blanco.
                x=np.clip(t/max(dur,.01),0,1)
                f=f if midi_exacto else plegar(f,100,240);ph=TAU*f*t
                curva=(1-x) if n<60 else x
                sig=.64*analogico(ph+.8*np.sin(TAU*(1.7+frac)*t),f,260+1700*curva,.23)
                sig+=0.0*noise(t,350,3400)*(.24+.76*np.sin(np.pi*x)**2)
                sig*=.30+.70*np.sin(np.pi*x)**.8
                amp=.19;pan=.32 if n<60 else -.28
            elif fx:
                f=f if midi_exacto else plegar(f,125,300)
                ph=TAU*(f*t+(70 if zen else -65)*.05*(1-np.exp(-t/.05)))
                cut=250+1600*np.exp(-t/.085)
                sig=.8*analogico(ph,f,cut,.42)+0.0*noise(t,650,4700)*np.exp(-t/.065)
                amp=.19;pan=(-1)**(int(a)//ppq%2)*.50
            else:
                # Conservar el registro escrito de los protagonistas melódicos.
                # Antes el techo de 330/420 Hz destruía el contraste de octavas.
                if not midi_exacto and not (arp or lead or eco or spiral): f=plegar(f,90 if pulse else 120,330)
                phase=TAU*f*t
                # Acento, apertura de filtro y timbre por función, no por campana.
                base,opening,res,amp,pan=(240,680,.10,.21,.16) if pulse else (380,1550,.24,.21,-.25) if acid else (500,2200,.22,.24,.22) if lead else (320,850,.12,.13,-.48) if spiral else (300,1250,.18,.18,.45) if eco else ((320,1250,.08,.17,.40) if zen else (270,950,.14,.16,.40)) if arp else (360,1550,.22,.20,-.33 if "contra" in name else .35)
                if gestos:
                    base,opening,res,amp,pan=(210,470,.08,.19,.12) if pulse else (270,1750,.47,.25,-.32) if acid else (280,780,.24,.17,.10) if lead else (240,810,.12,.12,-.52) if spiral else (230,780,.14,.16,.48) if eco else (230,1350,.12,.18,.38) if arp else (290,1050,.20,.18,-.35 if "contra" in name else .35)
                cut=base+opening*(.55+v/150)*(.78+.38*frac)*np.exp(-t/(.075 if acid else .045))
                sig=analogico(phase,f,cut,res,pulse=spiral or pulse)
                sig+=(.15 if arp or lead else .36)*bp(sig,450,3800)
                if arp: sig=(.66*sig+.34*np.sin(phase))*np.exp(-t/(.095 if zen else .060))
                if lead:
                    sig=.83*sig+.17*analogico(phase*1.006,f*1.006,cut*.82,.1)
                    if gestos: sig*=.78+.22*np.sin(TAU*3.5*t+frac*TAU)
                if gestos and acid:
                    # Resonancia y articulación variable, no un lead afilado.
                    sig=.79*sig+.21*np.sin(phase); sig=np.tanh(sig*1.45)
                if eco: sig*=.9+.1*np.sin(TAU*7*t)
            sig*=env
            if bass:
                beat=60/bpm
                fase=(start+t)%beat
                sig*=.25+.75*np.minimum(fase/.065,1)
            amp*=v/100
            if not bass and not pulse: amp*=1.05
            place(sig,start,amp,pan)
            if not bass:
                # El estéreo vive en la capa media. Dejar al bombo y sub en el centro.
                feedback=.38 if texture or pad else (.45 if zen else .40) if arp else .30 if eco or spiral else .22 if lead or acid else .12
                if gestos:
                    feedback=.43 if arp else .36 if spiral else .32 if eco or lead else .20 if acid else feedback
                wet(sig,start,amp,pan,feedback,diffuse=texture or pad,division=.75 if (zen or gestos) and (arp or eco or lead) else .5)
    mix=np.tanh(mix*1.12)
    mix*=.94 if nivel_fijo else .94/max(.94,np.max(np.abs(mix)))
    fade=round(SR*.7);mix[-fade:]*=np.linspace(1,0,fade)[:,None]
    out=path.with_name(path.stem+("_seco" if dry else "")+".mp3")
    subprocess.run(["ffmpeg","-y","-v","error","-f","f32le","-ar",str(SR),"-ac","2","-i","pipe:0","-c:a","libmp3lame","-b:a","192k",str(out)],input=mix.tobytes(),check=True)
    print(out,round(length/SR,2),float(np.max(np.abs(mix))),flush=True)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("midi",nargs="+",type=Path)
    parser.add_argument("--dry",action="store_true",help="Referencia sin delay/reverb, mismo MIDI")
    parser.add_argument("--gestos",action="store_true",help="Paleta de prueba V15")
    parser.add_argument("--pad-afinado",action="store_true",default=True,help="Pad sin desafinación y con registro MIDI intacto (predeterminado)")
    parser.add_argument("--pad-detune",action="store_false",dest="pad_afinado",help="Render de diagnóstico con el parche antiguo")
    parser.add_argument("--nivel-fijo",action="store_true",help="Misma ganancia de salida para comparar versiones")
    parser.add_argument("--midi-exacto",action="store_true",help="No plegar registros MIDI (revisión de hardware)")
    args=parser.parse_args()
    for p in args.midi: render(p,args.dry,args.gestos,args.pad_afinado,args.nivel_fijo,args.midi_exacto)
