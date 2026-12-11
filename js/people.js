// One entry per person. The page picks one from the web address:
//   index.html?for=yuyeon   index.html?for=ayda   index.html?for=sara
// To add someone: copy an entry, change the key, and fill in the fields below.
//   heading  - text at the top of the page
//   title    - name printed on the CD (also shown under the carousel)
//   sub      - small line under the title
//   playlist - Spotify playlist ID: the part after /playlist/ in the share link (before the ?)
//   colors   - the CD's two gradient colours
//   backdrop - room picture (made with blender/make_backdrop.sh; leave as img/room_render.jpg to share the default)
window.PEOPLE = {
  defaultKey: 'yuyeon',
  yuyeon: {
    heading: 'A mixtape for Yuyeon',
    title: "Neelab's Picks 4 U",
    sub: 'Spotify · songs picked for you',
    playlist: '0Mi7MlbM18xEku77jj4gF9',
    colors: ['#1db954', '#ff5fa2'],
    backdrop: 'img/room_yuyeon.jpg'
  },
  // PLACEHOLDERS - replace the title/sub/playlist with the real ones
  ayda: {
    heading: 'A mixtape for Ayda',
    title: "Neelab's Picks 4 Ayda",
    sub: 'Spotify · songs picked for you',
    playlist: '0Mi7MlbM18xEku77jj4gF9',
    colors: ['#7b5cff', '#ff9fd0'],
    backdrop: 'img/room_render.jpg'
  },
  sara: {
    heading: 'A mixtape for Sara',
    title: "Neelab's Picks 4 Sara",
    sub: 'Spotify · songs picked for you',
    playlist: '0Mi7MlbM18xEku77jj4gF9',
    colors: ['#ff8a5c', '#ffd23f'],
    backdrop: 'img/room_render.jpg'
  }
};
