import pathlib
import subprocess
import unittest


class CustomerRecordSummary(unittest.TestCase):
    def test_separate_awards(self):
        path = pathlib.Path(__file__).resolve().parents[1] / 'web/customer-portal.js'
        source = path.read_text(encoding='utf-8')
        start = source.index('function researchRecord(')
        end = source.index('\n', source.index('function reviewed(o)', start))
        subprocess.run(['node', '-e', source[start:end] + """
const assert = require('node:assert/strict');
const award = {customer_scope:{basis:'reviewed_award'}};
const result = {notice_context:{research_only:true}};
assert.equal(recordSummary([]), '0 alım kaydı · 0 araştırma kaydı');
assert.equal(recordSummary([{}, result, award]), '1 alım kaydı · 2 araştırma kaydı');
assert.equal(recordSummary([{...award,...result}]), '0 alım kaydı · 1 araştırma kaydı');
"""], check=True)
