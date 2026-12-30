"""Check case feature sources and the independent review gate."""

import asyncio
import json

from saos_dataset.extraction.case_features import reviewed_descriptions


def test_reviewed_first_instance_descriptions_do_not_need_a_confirmed_award():
    """Use qualifying first-instance facts and fall back only for missing fields.

    args:
        None.
    returns:
        None.
    """
    texts = {1: 'Upadek na schodach. Kwota 100 PLN.', 2: 'Złamana noga. Brak możliwości jazdy.'}
    rows = {key: {'saos_id': key, 'judgment_text': text,
                  'selected_record_json': json.dumps({'id': key, 'text': text}),
                  'target_json': json.dumps({'confirmed': key == 2})} for key, text in texts.items()}

    async def extract(server, text, config, identifier):
        """Return source quotes with one monetary candidate that must be ignored.

        args:
            server: Unused local worker.
            text: Exact normalized source.
            config: Still-missing field settings.
            identifier: Judgment ID.
        returns:
            Simulated candidates and source offsets.
        """
        fields = {'cause': 'Upadek na schodach.', 'damage': 'Kwota 100 PLN.'} if identifier == 1 else {
            'damage': 'Złamana noga.', 'limitations': 'Brak możliwości jazdy.',
        }
        if identifier == 2:
            assert set(config['fields']) == {'damage', 'limitations'}
        return {'features': fields, 'evidence': {key: [{
            'text': value, 'start': text.index(value), 'end': text.index(value) + len(value),
        }] for key, value in fields.items()}}

    config = {'fields': dict.fromkeys(('cause', 'damage', 'limitations'), 'Question')}
    values, evidence = asyncio.run(reviewed_descriptions(
        {'description_judgment_ids': [1, 2]}, rows, config, None, set, extractor=extract,
    ))
    assert values == {'cause': 'Upadek na schodach.', 'damage': 'Złamana noga.', 'limitations': 'Brak możliwości jazdy.'}
    assert evidence['cause']['saos_id'] == 1 and evidence['damage']['saos_id'] == 2
