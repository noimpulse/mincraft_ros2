from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from robot_studio.theme import configure_style


class Style:
    def __init__(self):self.configs={};self.maps={}
    def configure(self,name,**values):self.configs.setdefault(name,{}).update(values)
    def map(self,name,**values):self.maps.setdefault(name,{}).update(values)
    def color(self,name,key,state):
        for rule in self.maps.get(name,{}).get(key,[]):
            if all((s[1:] not in state) if s.startswith('!') else (s in state) for s in rule[:-1]):return rule[-1]
        return self.configs[name][key]


def luminance(hex_color):
    channels=[int(hex_color[i:i+2],16)/255 for i in (1,3,5)]
    linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in channels]
    return sum(c*w for c,w in zip(linear,(.2126,.7152,.0722)))


class ContrastTests(unittest.TestCase):
    def test_text_remains_readable_in_widget_states(self):
        style=Style();configure_style(style)
        for name in ('TButton','TNotebook.Tab','Treeview.Heading'):
            for state in (set(),{'active'},{'pressed'},{'focus'},{'selected'}):
                with self.subTest(widget=name,state=state):
                    fg=luminance(style.color(name,'foreground',state));bg=luminance(style.color(name,'background',state))
                    self.assertGreaterEqual((max(fg,bg)+.05)/(min(fg,bg)+.05),4.5)

if __name__=='__main__':unittest.main()
