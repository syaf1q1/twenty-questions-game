// Original 12x12 pixel-art avatars in a retro arcade style.
// Each row is 12 characters; '.' is transparent, other letters map to the palette.
// The ids must match AVATARS in twenty/auth.py.

export interface Avatar {
  id: string
  name: string
  tile: string // background colour of the avatar tile
  palette: Record<string, string>
  grid: string[]
}

const K = '#1a1033' // outline used by every sprite

export const AVATARS: Avatar[] = [
  {
    id: 'runner', name: 'Runner', tile: '#20305f',
    palette: { k: K, b: '#3d6bff', s: '#ffcc99', r: '#ff4d4d' },
    grid: [
      '....kkkk....',
      '...kbbbbk...',
      '..kbbbbbbk..',
      '..kssssssk..',
      '..kskssksk..',
      '..kssssssk..',
      '...kssssk...',
      '..kbbrrbbk..',
      '.kbbbbbbbbk.',
      '.ksbbbbbbsk.',
      '..kbbkkbbk..',
      '..kkk..kkk..',
    ],
  },
  {
    id: 'boo', name: 'Boo', tile: '#3b2160',
    palette: { k: K, p: '#b066ff', w: '#ffffff' },
    grid: [
      '....kkkk....',
      '..kkppppkk..',
      '.kppppppppk.',
      '.kpwwppwwpk.',
      '.kpwkppwkpk.',
      'kppppppppppk',
      'kpppkkkkpppk',
      'kppppppppppk',
      'kppppppppppk',
      'kppppppppppk',
      'kppkppppkppk',
      '.kk.kkkk.kk.',
    ],
  },
  {
    id: 'cyclops', name: 'Cyclops', tile: '#5a3014',
    palette: { k: K, o: '#ff9a3c', w: '#ffffff' },
    grid: [
      '....kkkk....',
      '..kkooookk..',
      '.kooooooook.',
      '.koowwwwook.',
      'koowwkkwwook',
      'koowwkkwwook',
      'kooowwwwoook',
      'kooooooooook',
      'koookkkkoook',
      '.kooooooook.',
      '..kkooookk..',
      '.kk.kkkk.kk.',
    ],
  },
  {
    id: 'robo', name: 'Robo', tile: '#24314a',
    palette: { k: K, r: '#ff4d4d', g: '#9aa4b8', c: '#4cc9f0', s: '#6b7489', y: '#ffc857' },
    grid: [
      '.....rr.....',
      '.....kk.....',
      '..kkkkkkkk..',
      '..kggggggk..',
      '..kgcggcgk..',
      '..kggggggk..',
      '..kgkkkkgk..',
      '..kkkkkkkk..',
      '.kssssssssk.',
      'kksyssssyskk',
      '.kssssssssk.',
      '..kk....kk..',
    ],
  },
  {
    id: 'kitty', name: 'Kitty', tile: '#4a3317',
    palette: { k: K, o: '#f2b05e', g: '#2fd38a', p: '#ff8fb1' },
    grid: [
      '.k........k.',
      '.kk......kk.',
      '.kok....kok.',
      '.koooooooook',
      'kooooooooook',
      'koogkookgook',
      'kooooppooook',
      'kooookkooook',
      '.kooooooook.',
      '..kkooooook.',
      '..kooooook..',
      '..kk.kk.kkk.',
    ],
  },
  {
    id: 'wizard', name: 'Wizard', tile: '#2a2366',
    palette: { k: K, p: '#6d5dfc', y: '#ffc857', s: '#ffcc99', w: '#f2f2f2' },
    grid: [
      '.....kk.....',
      '....kppk....',
      '...kpppyk...',
      '..kpppppk...',
      '.kkkkkkkkkk.',
      '..kssssssk..',
      '..kskssksk..',
      '..kwwwwwwk..',
      '.kpwwwwwwpk.',
      '.kppwwwwppk.',
      '.kppppppppk.',
      '..kkkkkkkk..',
    ],
  },
  {
    id: 'knight', name: 'Knight', tile: '#3a2030',
    palette: { k: K, m: '#c0c7d6', r: '#d63d5c', y: '#ffc857' },
    grid: [
      '....kkkk....',
      '...kmmmmk...',
      '..kmmmmmmk..',
      '..kmkkkkmk..',
      '..kmmmmmmk..',
      '..kmmrrmmk..',
      '...kmmmmk...',
      '.kkrrrrrrkk.',
      'kmkrryyrrkmk',
      'kmkrrrrrrkmk',
      '..kmmkkmmk..',
      '..kkk..kkk..',
    ],
  },
  {
    id: 'slime', name: 'Slime', tile: '#163d2e',
    palette: { k: K, g: '#2fd38a', l: '#b6f5d8' },
    grid: [
      '............',
      '............',
      '.....kk.....',
      '....kggk....',
      '...kgglgk...',
      '..kgggglgk..',
      '.kggkggkggk.',
      '.kggkggkggk.',
      'kggggggggggk',
      'kgggkkkkgggk',
      'kggggggggggk',
      '.kkkkkkkkkk.',
    ],
  },
  {
    id: 'astro', name: 'Astro', tile: '#152a4f',
    palette: { k: K, w: '#eef0ff', c: '#3d6bff', l: '#8fd3ff', r: '#ff4d4d' },
    grid: [
      '...kkkkkk...',
      '..kwwwwwwk..',
      '.kwkkkkkkwk.',
      '.kwkcccckwk.',
      '.kwkcclckwk.',
      '.kwkkkkkkwk.',
      '..kwwwwwwk..',
      '.kwwwrrwwwk.',
      'kwwwwwwwwwwk',
      'kwkwwwwwwkwk',
      '..kwwkkwwk..',
      '..kkk..kkk..',
    ],
  },
  {
    id: 'explorer', name: 'Explorer', tile: '#1d3b3a',
    palette: { k: K, h: '#5a3a22', o: '#ffc857', s: '#ffcc99', p: '#ff8fb1', t: '#1fa39a', c: '#c9a86a' },
    grid: [
      '...kkkkkk...',
      '..khhhhhhk..',
      '.khoohoohhk.',
      '.khhhhhhhhk.',
      '.khsssssshk.',
      '.khsksskshk.',
      '.khssppsshk.',
      '.khhsssshhk.',
      '.khttttttk..',
      '..kttttttk..',
      '..kcccccck..',
      '..kcck.kcck.',
    ],
  },
]

// The game host's face in the chat (not selectable by players).
export const HOST_AVATAR: Avatar = {
  id: 'host', name: 'Host', tile: '#2a2366',
  palette: { k: K, b: '#6d5dfc', w: '#ffffff' },
  grid: [
    '.kkkkkkkkkk.',
    'kbbbbbbbbbbk',
    'kbbbwwwwbbbk',
    'kbbwwbbwwbbk',
    'kbbbbbbwwbbk',
    'kbbbbbwwbbbk',
    'kbbbbwwbbbbk',
    'kbbbbwwbbbbk',
    'kbbbbbbbbbbk',
    'kbbbbwwbbbbk',
    'kbbbbbbbbbbk',
    '.kkkkkkkkkk.',
  ],
}

// Mind Maze ghosts (not selectable by players).
const ghost = (id: string, body: string): Avatar => ({
  id, name: 'Ghost', tile: 'transparent',
  palette: { k: K, p: body, w: '#ffffff', b: '#1a1033' },
  grid: [
    '....kkkk....',
    '..kkppppkk..',
    '.kppppppppk.',
    '.kpwwppwwpk.',
    '.kpwbppwbpk.',
    'kppppppppppk',
    'kppppppppppk',
    'kppppppppppk',
    'kppppppppppk',
    'kppppppppppk',
    'kppkppppkppk',
    '.kk.kkkk.kk.',
  ],
})
export const GHOSTS: Avatar[] = [ghost('ghost-pink', '#ff6fa8'), ghost('ghost-blue', '#4cc9f0'), ghost('ghost-orange', '#ff9a3c')]

export const AVATAR_BY_ID: Record<string, Avatar> = Object.fromEntries([...AVATARS, HOST_AVATAR, ...GHOSTS].map(a => [a.id, a]))
