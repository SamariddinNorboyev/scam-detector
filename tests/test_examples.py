"""The examples written inside the code comments must stay true."""

import doctest
import unittest

import scamdet.app.answer
import scamdet.attack
import scamdet.collect.bot
import scamdet.masking
import scamdet.models.softmax
import scamdet.predict
import scamdet.public
import scamdet.text
import scamdet.voice

MODULES = (scamdet.masking, scamdet.text, scamdet.public, scamdet.predict, scamdet.collect.bot,
           scamdet.app.answer, scamdet.attack, scamdet.models.softmax, scamdet.voice)


def load_tests(loader, tests, ignore):
    for module in MODULES:
        tests.addTests(doctest.DocTestSuite(module))
    return tests


if __name__ == "__main__":
    unittest.main()
