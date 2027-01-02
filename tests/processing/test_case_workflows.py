"""Exercise the complete case workflow with isolated ZenML storage."""

import json
import os
import subprocess
import sys
from decimal import Decimal
from importlib import import_module
from pathlib import Path


def test_case_workflows_round_trip(tmp_path):
    """Verify actual decorated steps and artifact handoffs without external services.

    args:
        tmp_path: Isolated ZenML configuration and artifact root.
    returns:
        None.
    """
    result = subprocess.run([sys.executable, __file__, str(tmp_path / 'artifacts')],
                            capture_output=True, text=True, timeout=100, check=False,
                            env={**os.environ, 'ZENML_CONFIG_PATH': str(tmp_path / 'zenml'), 'ZENML_ANALYTICS_OPT_IN': 'false'})
    assert result.returncode == 0, result.stdout + result.stderr


def collection_rows(*args):
    """Supply complete judgment fixtures without network acquisition.

    args:
        args: Unused collection settings.
    returns:
        Judgment rows covering independent cases.
    """
    from saos_dataset.storage.parquet import split_judgment

    rows = []
    for identifier in range(1, 41):
        text = f'WYROK\nzasądza {1000 + identifier} zł\nUZASADNIENIE\nOpis zdarzenia.'
        ruling, reasoning = split_judgment(text)
        day = '2024-01-03'
        record = {'id': identifier, 'text': text, 'judgmentDate': day,
                  'courtCases': [{'caseNumber': f'I C {identifier}/24'}],
                  'division': {'court': {'name': 'Sąd Okręgowy w Krakowie', 'type': 'REGIONAL'}}}
        rows.append(dict(saos_id=identifier, judgment_date=day, selected_record_json=json.dumps(record),
                         judgment_text=text, ruling_text=ruling, reasoning_text=reasoning,
                         selection_status='selected', rejection_reason=None, target_json=None,
                         features_json=None, target_total_pln=None, eligible=None))
    return rows


async def target_rows(rows, config):
    """Supply deterministic target extraction results.

    args:
        rows: Collected judgments.
        config: Unused extraction configuration.
    returns:
        Judgments with confirmed target amounts.
    """
    return [{**row, 'target_json': json.dumps({'confirmed': True, 'injured_party_count': 2}),
             'target_total_pln': Decimal(1000 + row['saos_id'])} for row in rows]


def run_smoke(output_directory):
    """Run the real local steps with deterministic external boundaries.

    args:
        output_directory: Temporary ZenML artifact store.
    returns:
        None.
    """
    import numpy as np
    import pyarrow.parquet as pq
    from zenml.enums import ArtifactType
    from zenml.utils.source_utils import set_custom_source_root

    set_custom_source_root(str(Path(__file__).resolve().parents[2] / 'src'))
    from saos_dataset.preprocessing.case_embeddings import case_embeddings
    from saos_dataset.storage.cases import EMBEDDING_DIMENSION
    from saos_workflows.execution import run_local_stage

    collect, target, case, feature, prepare, train = [import_module('saos_workflows.pipelines.' + name) for name in (
        'collect_cases', 'find_targets', 'build_case_dataset', 'extract_features', 'prepare_training_data', 'train_regressor',
    )]

    async def case_features(cases, judgments, config, review_model):
        """Call the tabular feature assembly and supply a controlled review result.

        args:
            cases: Resolved case rows.
            judgments: Pinned source judgments.
            config: Actual extraction config.
            review_model: Optional model ID, used only to select the fixture path.
        returns:
            Feature rows with deterministic text eligibility.
        """
        rows = await feature.enrich_cases(cases, judgments, config, ([], {}, {}))
        if review_model:
            for row in rows:
                if row['case_id'] % 3:
                    row.update(damage='Złamana noga.', text_eligible=True)
        return rows

    def encode(records, field, settings, cache):
        """Create fixed-width vectors without loading MiniLM.

        args:
            records: Reviewed text records.
            field: Text field to encode.
            settings: Unused encoder settings.
            cache: Unused cache.
        returns:
            Fixed-width vectors and the original presence mask.
        """
        present = np.array([row[field] is not None for row in records])
        return np.ones((present.sum(), EMBEDDING_DIMENSION)), present

    def run(pipeline, **kwargs):
        """Execute on the temporary local ZenML store.

        args:
            pipeline: Decorated pipeline.
            kwargs: Pipeline inputs.
        returns:
            Completed pipeline run.
        """
        return run_local_stage(pipeline, kwargs, output_directory)

    def version(result, name, output='output'):
        """Select an exact step artifact from a completed run.

        args:
            result: Completed run.
            name: Stage or step stem.
            output: Named output within the step.
        returns:
            Artifact version.
        """
        return result.steps[f'{name}_step'].outputs[output][0]

    collect.collect_case_rows = collection_rows
    target.find_target_rows = target_rows
    feature.extract_with_worker = case_features
    import_module('saos_dataset.processing.localities').match_locality = lambda *args: (None, 'fixture')
    prepare.case_embeddings = lambda rows, settings: case_embeddings(rows, settings, encoder=encode)
    collection = run(collect.collect_cases, start_date='2024-01-01', end_date='2024-01-03', phrases=['zadośćuczynienie'])
    targets = run(target.find_targets, artifact_id=str(version(collection, 'collect_cases').id))
    cases = run(case.build_case_dataset, artifact_id=str(version(targets, 'find_targets').id))
    case_id = str(version(cases, 'build_case_dataset').id)
    tabular = run(feature.extract_features, artifact_id=case_id)
    baseline = run(prepare.prepare_training_data, artifact_id=str(version(tabular, 'extract_features').id))
    prepared = version(baseline, 'prepare_training_data')
    matrix = pq.read_table(prepared.load().uri)
    assert set(matrix['partition'].to_pylist()) == {'train', 'validation', 'test'}
    state = version(baseline, 'prepare_training_data', 'preprocessors').load()
    assert len(state) == 6 and state['-1']['text'] is None
    model_run = run(train.train_regressor, prepared_artifact_id=str(prepared.id))
    model_version = version(model_run, 'train_regressor', 'model')
    assert model_version.type == ArtifactType.MODEL
    model = model_version.load()
    assert model['prepared_artifact_id'] == str(prepared.id)
    final_train = [row for row in matrix.to_pylist() if row['fold'] == -1 and row['partition'] == 'train']
    expected = np.median([row['y'] for row in final_train])
    np.testing.assert_allclose(model['estimator'].predict([final_train[0]['x']]), [expected])
    split = version(baseline, 'create_splits')
    reviewed = run(feature.extract_features, artifact_id=case_id, review_model='controlled')
    trained = run(prepare.prepare_training_data, artifact_id=str(version(reviewed, 'extract_features').id),
                  split_artifact_id=str(split.id), include_text=True)
    assert pq.read_table(version(trained, 'create_splits').load().uri).to_pylist() == pq.read_table(split.load().uri).to_pylist()
    vectors = pq.read_table(version(trained, 'embed_descriptions').load().uri)
    assert vectors.num_rows == 40 and vectors['damage_embedding'].type.list_size == EMBEDDING_DIMENSION
    matrix = pq.read_table(version(trained, 'prepare_training_data').load().uri)
    assert set(matrix['case_id'].to_pylist()) == {key for key in range(1, 41) if key % 3}
    reused = run(prepare.prepare_training_data, artifact_id=str(version(reviewed, 'extract_features').id),
                 split_artifact_id=str(split.id), include_text=True,
                 embeddings_artifact_id=str(version(trained, 'embed_descriptions').id))
    assert 'embed_descriptions_step' not in reused.steps
    assert pq.read_table(version(reused, 'prepare_training_data').load().uri).equals(matrix, check_metadata=False)


if __name__ == '__main__':
    run_smoke(sys.argv[1])
