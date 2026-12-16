"""Persistent revision tracking, with explicit callback suppression for transactions."""

from __future__ import annotations

from contextlib import contextmanager

from .core import STAGES, affected_stages

_mutation_depth = 0


@contextmanager
def transaction():
    global _mutation_depth
    _mutation_depth += 1
    try:
        yield
    finally:
        _mutation_depth -= 1


def callbacks_suspended() -> bool:
    return _mutation_depth > 0


def find_project(scene, project_id: str):
    settings = getattr(scene, "mold_workflow", None)
    if settings is None:
        return None
    return next((item for item in settings.projects if item.uuid == project_id), None)


def active_project(scene):
    settings = getattr(scene, "mold_workflow", None)
    if settings is None or not settings.projects:
        return None
    if settings.active_project_index >= len(settings.projects):
        return None
    return settings.projects[settings.active_project_index]


def initialize_stages(project) -> None:
    for key in STAGES:
        if project.stages.get(key) is None:
            stage = project.stages.add()
            stage.name = key
            stage.reason = "Not generated yet"


def invalidate(project, change: str, reason: str) -> None:
    initialize_stages(project)
    with transaction():
        touched = False
        for key in affected_stages(change):
            stage = project.stages[key]
            # Coalesce repeated dependency-graph notifications while preserving
            # the first reason and accepted output. No revision churn on redraw.
            if not stage.dirty:
                stage.input_revision += 1
                stage.dirty = True
                stage.reason = reason
                touched = True
            elif not stage.has_result and stage.reason == "Not generated yet":
                stage.reason = reason
        if touched:
            project.revision += 1


def accept_stage(project, key: str, description: str) -> None:
    initialize_stages(project)
    with transaction():
        stage = project.stages[key]
        stage.has_result = True
        stage.dirty = False
        stage.result_revision = stage.input_revision
        stage.reason = description


def stage_status(project, key: str) -> str:
    stage = project.stages.get(key)
    if stage is None or not stage.has_result:
        return "EMPTY"
    return "STALE" if stage.dirty else "READY"
