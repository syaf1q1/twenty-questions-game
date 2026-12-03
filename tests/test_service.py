import pytest

from twenty import maze, rules
from twenty.service import GameService, leaderboard


@pytest.fixture(scope="module")
def games():
    return GameService()


def test_classic_game_needs_start_then_plays(games, new_player):
    _, user = new_player()
    game = games.create(user["id"], "medium")
    with pytest.raises(rules.BadMove):
        games.play(user["id"], game["id"], "ask", "Is it big?")  # paused until Start
    games.play(user["id"], game["id"], "start", None)
    game = games.play(user["id"], game["id"], "ask", "Is it big?")
    assert game["used"] == 1 and game["history"][-1]["text"] == "yes"
    assert game["answer"] is None  # never sent while playing


def test_easy_hint_unlocks_after_three_moves(games, new_player):
    _, user = new_player()
    game = games.create(user["id"], "easy")
    games.play(user["id"], game["id"], "start", None)
    with pytest.raises(rules.BadMove):
        games.play(user["id"], game["id"], "hint", None)
    for _ in range(3):
        games.play(user["id"], game["id"], "ask", "Is it alive?")
    assert games.play(user["id"], game["id"], "hint", None)["hints_used"] == 1


def test_hard_has_no_hints(games, new_player):
    _, user = new_player()
    game = games.create(user["id"], "hard")
    games.play(user["id"], game["id"], "start", None)
    with pytest.raises(rules.BadMove):
        games.play(user["id"], game["id"], "hint", None)


def test_win_goes_on_the_leaderboard(games, new_player):
    _, user = new_player()
    game = games.create(user["id"], "medium")
    games.play(user["id"], game["id"], "start", None)
    from twenty import db
    with db.connect() as conn:
        secret = conn.execute("SELECT secret_id FROM games WHERE id = %s", (game["id"],)).fetchone()["secret_id"]
    won = games.play(user["id"], game["id"], "guess", rules.BY_ID[secret]["name"])
    assert won["status"] == "won" and won["score"] > 0
    assert user["username"] in [row["username"] for row in leaderboard()]


def test_another_player_cannot_see_my_game(games, new_player):
    _, me = new_player()
    _, other = new_player()
    game = games.create(me["id"])
    with pytest.raises(Exception):
        games.view(other["id"], game["id"])


@pytest.mark.parametrize("level", ["easy", "medium", "hard"])
def test_maze_levels_and_walls(level, new_player):
    _, user = new_player()
    mazes = maze.MazeService()
    game = mazes.create(user["id"], level)
    assert game["size"] == maze.LEVELS[level]["size"]
    mazes.act(user["id"], game["id"], "start")
    # walking into the outer wall does not move the player
    after = mazes.act(user["id"], game["id"], "move", steps="U" * 5 + "L" * 5)
    assert after["pos"] == list(maze.START)
    assert after["answer"] is None
    with pytest.raises(rules.BadMove):
        mazes.act(user["id"], game["id"], "guess", text="penguin")  # not at the vault
