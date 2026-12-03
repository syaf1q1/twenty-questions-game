<script setup lang="ts">
interface Row {
  rank: number; username: string; player_id: string; avatar: string; played: number
  wins: number; best: number | null; points: number; win_rate: number; fastest?: number | null
}
const { api, user } = useAuth()
const rows = ref<Row[]>([])
const error = ref('')
const loading = ref(true)
const medals = ['🥇', '🥈', '🥉']
const mode = ref<'classic' | 'maze'>('classic')

/** 49 -> "49s", 83 -> "1:23" */
function time(s?: number | null) {
  if (s == null) return '–'
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

async function load() {
  loading.value = true
  try {
    rows.value = (await api<{ rows: Row[] }>(`/leaderboard?mode=${mode.value}`)).rows
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(mode, load)
</script>

<template>
  <div>
    <div class="page-title">
      <h1>Leaderboard</h1>
      <button class="btn ghost" @click="load">Refresh</button>
    </div>
    <div class="mode board-mode">
      <button class="btn ghost" :class="{ active: mode === 'classic' }" @click="mode = 'classic'">Classic</button>
      <button class="btn ghost" :class="{ active: mode === 'maze' }" @click="mode = 'maze'">Mind Maze</button>
    </div>
    <div class="card">
      <p class="hint-text" style="margin-top:0">
        Each win scores 100 points minus 5 for every extra move (minimum 10)<template v-if="mode === 'maze'">, plus up to 30 for speed (1 point per 6 seconds left)</template>.
        Ties are broken by wins, then {{ mode === 'maze' ? 'fastest win' : 'best game, then fastest win' }}.
      </p>
      <div v-if="loading">Loading…</div>
      <div v-else-if="error" class="alert error">{{ error }}</div>
      <p v-else-if="!rows.length" class="empty" style="padding:30px">No finished games yet. Be the first!</p>
      <div v-else class="table-wrap"><table>
        <thead>
          <tr>
            <th>#</th><th>Player</th><th>Player ID</th>
            <th class="num">Points</th><th class="num">Wins</th><th class="num">Played</th>
            <th class="num">Win %</th><th class="num">Best</th><th class="num">Fastest</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.player_id" :class="{ me: user?.player_id === r.player_id }">
            <td><span v-if="r.rank <= 3" class="medal">{{ medals[r.rank - 1] }}</span><span v-else>{{ r.rank }}</span></td>
            <td><span class="player-cell"><PixelAvatar :id="r.avatar" :size="32" /><b>{{ r.username }}</b></span></td>
            <td><span class="pill">{{ r.player_id }}</span></td>
            <td class="num"><b>{{ r.points }}</b></td>
            <td class="num">{{ r.wins }}</td>
            <td class="num">{{ r.played }}</td>
            <td class="num">{{ r.win_rate }}%</td>
            <td class="num">{{ r.best ? `${r.best} ${r.best === 1 ? 'move' : 'moves'}` : '–' }}</td>
            <td class="num">{{ time(r.fastest) }}</td>
          </tr>
        </tbody>
      </table></div>
    </div>
  </div>
</template>
