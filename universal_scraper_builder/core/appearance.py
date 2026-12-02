"""Validated appearance presets and colour contrast helpers, independent of Qt."""
import re

PRESETS = {
    "Light": {"background":"#F1F3F5","panel":"#FFFFFF","text":"#20242B",
              "border":"#677382","accent":"#2459B8","selection":"#D4E4FC"},
    "Dark": {"background":"#20242B","panel":"#2B3039","text":"#E8EDF4",
             "border":"#8993A3","accent":"#2459B8","selection":"#354E72"},
    "Midnight": {"background":"#171B26","panel":"#242A3A","text":"#E6EDF7",
                 "border":"#8292AB","accent":"#6545A7","selection":"#42365E"},
}
KEYS = tuple(PRESETS["Dark"])
MODES = ("System","Light","Dark","Midnight","Custom")

def validate_appearance(mode, colors, font_size):
    if mode not in MODES or type(font_size) is not int or not 9 <= font_size <= 18:
        raise ValueError("Invalid appearance mode or font size")
    if not isinstance(colors,dict) or set(colors)!=set(KEYS):
        raise ValueError("Invalid appearance colour fields")
    if any(not isinstance(v,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",v) for v in colors.values()):
        raise ValueError("Colours must use #RRGGBB")
    return {k:v.upper() for k,v in colors.items()}

def luminance(color):
    rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    rgb=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
    return sum(v*w for v,w in zip(rgb,(0.2126,0.7152,0.0722)))

def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)))
    return (y+0.05)/(x+0.05)

def foreground(color):
    return "#FFFFFF" if contrast(color,"#FFFFFF")>=contrast(color,"#000000") else "#000000"

def contrast_warnings(colors):
    result=[]
    for a,b,minimum in (("text","background",4.5),("text","panel",4.5),
                       ("text","selection",4.5),("border","panel",3.0),("border","background",3.0)):
        ratio=contrast(colors[a],colors[b])
        if ratio<minimum:
            result.append(f"{a} / {b}: {ratio:.2f}:1 (recommended {minimum}:1)")
    return result
