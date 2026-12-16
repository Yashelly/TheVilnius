"""Adapt a simple gabled hall to the recorded Biblijos Kelias elevations."""

from .gabled_hall import gabled_hall


def prayer_house(model, frame):
    ridge = frame["height"]
    point = gabled_hall(model, frame, 7.3, ridge, "#e5e0d4", "#654444")
    faces = [[0, 1, 2], [0, 2, 3]]
    for side in (-.003, 1.003):
        for bay in range(6):
            along = (bay + .5) / 6
            for sill, top in ((1.2, 2.55), (4.5, 6.05)):
                model.mesh([point(along-.038, side, sill), point(along+.038, side, sill),
                            point(along+.038, side, top), point(along-.038, side, top)],
                           faces, "#596d77")

    # The unchanged southern gable carries the cross on the published elevation.
    south = 1.004 if point(1, .5, 0)[2] > point(0, .5, 0)[2] else -.004
    north = 1 - south
    for center in (.35, .50, .65):
        model.mesh([point(south, center-.02, 1.15), point(south, center+.02, 1.15),
                    point(south, center+.02, 2.25), point(south, center-.02, 2.25)], faces, "#596d77")
    for end, left, right, bottom, top, color in (
        (south, .475, .525, 3.4, 9.0, "#976d5b"),
        (south, .365, .635, 6.9, 7.45, "#976d5b"),
        (north, .415, .585, 0, 2.5, "#4e595a"),
    ):
        model.mesh([point(end, left, bottom), point(end, right, bottom),
                    point(end, right, top), point(end, left, top)], faces, color)
