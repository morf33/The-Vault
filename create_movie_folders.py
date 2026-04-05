from __future__ import annotations

from pathlib import Path


def read_movie_names(list_path: Path) -> list[str]:
    movies: list[str] = []

    for raw_line in list_path.read_text(encoding="utf-8").splitlines():
        movie_name = raw_line.strip()
        if not movie_name or movie_name.startswith("#"):
            continue
        movies.append(movie_name)

    return movies


def unique_folder_path(parent: Path, folder_name: str) -> Path:
    candidate = parent / folder_name
    index = 1

    while candidate.exists() and not candidate.is_dir():
        candidate = parent / f"{folder_name}_{index}"
        index += 1

    return candidate


def create_movie_folders(
    list_path: Path,
    destination_root: Path,
    dummy_filename: str = "dummy.txt",
    dummy_contents: str = "Placeholder file for Radarr import.\n",
) -> tuple[list[Path], int]:
    movie_names = read_movie_names(list_path)
    created_folders: list[Path] = []
    existing_folder_count = 0

    destination_root.mkdir(parents=True, exist_ok=True)

    for movie_name in movie_names:
        folder_path = unique_folder_path(destination_root, movie_name)
        folder_already_exists = folder_path.exists() and folder_path.is_dir()
        folder_path.mkdir(parents=True, exist_ok=True)

        dummy_path = folder_path / dummy_filename
        if not dummy_path.exists():
            dummy_path.write_text(dummy_contents, encoding="utf-8")

        created_folders.append(folder_path)
        if folder_already_exists:
            existing_folder_count += 1

    return created_folders, existing_folder_count
