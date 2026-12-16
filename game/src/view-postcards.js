// The link always contains the camera. The cover is a nearby authored view, selected locally.
const areas = [
  ['hill', 'Gediminas Hill', 25.29046, 54.6867, 330, 'Follow the castle paths down to the square, then cross the Neris to the glass towers.'],
  ['old', 'Cathedral Square', 25.2878, 54.68565, 370, 'Start at the bell tower. Look up at the castle or follow the avenue west from the square.'],
  ['uzupis', 'Užupis', 25.29563, 54.68166, 540, 'Cross the Vilnia, peek into the courtyards and follow the river as it bends around the Old Town.'],
  ['sky', 'Šnipiškės', 25.27764, 54.695, 610, 'Fly between the towers on the north bank and find the wooden houses just behind them.'],
  ['centre', 'Vilnius Old Town', 25.2877, 54.6807, 770, 'Follow the red roofs and narrow streets from Town Hall towards the cathedral.'],
];
const panorama = ['river', 'Vilnius', null, null, null, 'Fly over the Neris, follow a bus or turn the clock to see the city light up.'];

export const views = [...areas, panorama];
export function prepareShare(url, night) {
  const [lon,lat,distance] = (url.searchParams.get('cam') || '').split(',').map(Number);
  if (!Number.isFinite(distance) || distance <= 0) return;
  let cover = panorama, closest = Infinity;
  if (distance < 1500) {
    for (const area of areas) {
      const metres = Math.hypot((lon-area[2])*64400, (lat-area[3])*111132);
      if (metres < area[4] && metres < closest) {
        cover = area;
        closest = metres;
      }
    }
  }
  url.pathname = '/view/' + cover[0] + (night ? '-night/' : '-day/');
}
