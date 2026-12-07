import ast
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]


class StudioUpdateTests(unittest.TestCase):
    def test_monitor_cannot_publish_commands(self):
        tree=ast.parse((ROOT/'robot_studio/app.py').read_text(encoding='utf-8'))
        calls=[n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        self.assertNotIn('create_publisher',calls)

    def test_no_manual_drive_widgets_or_keyboard_handlers(self):
        tree=ast.parse((ROOT/'robot_studio/app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        names={n.name for n in cls.body if isinstance(n,ast.FunctionDef)}
        self.assertFalse(names & {'key_down','key_up','apply_wheels','motion','pad_down','pad_up','start_bridge','start_worker','run_lab','run_code','build_examples'})
        dashboard=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='build_dashboard')
        widgets=[n.func.attr for n in ast.walk(dashboard) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        self.assertFalse(set(widgets) & {'Entry','Spinbox','Scale','Combobox','Checkbutton'})

    def test_release_has_no_packager_or_log_export(self):
        tree=ast.parse((ROOT/'robot_studio/app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        methods={n.name for n in cls.body if isinstance(n,ast.FunctionDef)}
        self.assertFalse(methods & {'build_studio','build_mod','save_log','current_mod'})
        source=(ROOT/'robot_studio/app.py').read_text(encoding='utf-8')
        self.assertIn("payload/rosrobot-studio.jar",source)
        self.assertNotIn("DATA/'artifacts/rosrobot-studio.jar'",source)

if __name__=='__main__':unittest.main()
