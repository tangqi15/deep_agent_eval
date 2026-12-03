from ai_eval.benchmarks.experiment import run_experiment
from ai_eval.benchmarks.dataset import get_all_datasets


def run_benchmark(dataset_name: str, evaluation_profile: str = "default"):
    exp_name = f"实验数据集:{dataset_name}"
    description = f"对实验数据集{dataset_name}的离线评估"
    return run_experiment(
        exp_name, dataset_name, description, evaluation_profile=evaluation_profile
    )


def run_all_benchmarks():
    datasets = get_all_datasets()
    return [run_benchmark(ds.name) for ds in datasets]
