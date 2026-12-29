import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import engine
import store
import upgrade
from intelligence import enrich,score,extract

class UpgradeTests(unittest.TestCase):
    def test_missed_fields(self):
        text=('Accreditations NABH NABL Number of beds 750. First kidney transplant happened in 1981. '
              'Facilities Safe in the room International Cuisine Restaurant Health insurance coordination '
              'Infrastructure three cardiac Cath labs.')
        f=enrich(text,{'services':['International Cuisine Restaurant']})
        self.assertEqual(f['services'],['cardiac Cath labs'])
        self.assertEqual(f['accreditation'],'NABH, NABL')
        self.assertIsNone(f['insurance'])
        self.assertEqual(f['beds'],750)
        self.assertEqual(extract('upcoming cardiac cath labs and no oncology'),[])
        self.assertRaises(ValueError,enrich,'ATM Restaurant',{})
        self.assertEqual(sum(score(f).values()),65)
        self.assertEqual(extract('kidney transplant unit'),['kidney transplant unit'])

    def test_bounds_and_draft(self):
        f=enrich('Cardiology, cardiac surgery, neurology, urology. Cashless facilities. NABH accredited. Number of beds 800',{})
        self.assertEqual(sum(score(f).values()),100)
        draft={'subject':'Cardiology','body':'Cardiology AI claims diet on request','follow_up':'Check'}
        self.assertRaises(ValueError,engine.validate,draft,f['services'])

    def test_reversible_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(store,'DB',Path(tmp)/'test.db'):
            store.setup(False)
            row=json.loads((store.ROOT/'sample.json').read_text())[0]
            row.pop('scoring_version',None)
            row['origin']='Live'
            store.add(row)
            store.change(1,'Save',dict(row['draft'],follow_up='My edited follow-up'),3)
            before=store.all_rows()[0]
            upgrade.migrate()
            upgrade.migrate()
            after=store.all_rows()[0]
            self.assertEqual(before['draft'],after['draft'])
            self.assertEqual(len(after['history']),5)
            backup,=list((Path(tmp)/'backups').glob('*.db'))
            with sqlite3.connect(backup) as db:
                self.assertEqual(db.execute('select count(*) from events').fetchone()[0],4)
