// Local creative placements, in WGS84. Dimensions, offsets, jokes and illustrative props are synthetic.
// Each shape pack loads on demand. No coordinates or hidden titles enter the social card.
const catalogue = [
  ["score", [25.25419183,54.70897803,-29,0,1.22], "All In", "The house always wins.", "A former partner of a fund involved in the stadium project was investigated over alleged gambling losses.", "M5 11l10-6 7 12-10 6zM17 7l9-2 4 17-11 3M10 13l5-3-1 8M23 11h4l-2 6M6 29h21"],
  ["flat", [25.2704986,54.68881509,-9,0,0.98], "Flat Rate", "Parking problem solved.", "In 2011 the mayor staged a stunt in which a car blocking a cycle lane got flattened.", "M2 21h28v5H2zM6 21l4-5h10l5 5M8 26v2m16-2v2M16 3v9m-4-4 4 4 4-4"],
  ["hoop", [25.21470085,54.68715766,0,155,1.08], "Nothing but Net", "The tallest player in Lithuania.", "For EuroBasket 2011 the TV Tower wore a giant basketball hoop.", "M3 12q13-4 26 0-13 5-26 0M5 14l5 15h12l5-15M10 16l10 13M21 16 11 29M16 3a4 4 0 1 0 .1 0"],
  ["shell", [25.2955036,54.68063915,-30,0,0.84], "Early Access", "Your angel is still buffering.", "An egg stood on the pedestal while the sculptor finished the Angel of Užupis.", "M6 17l5 5 5-6 4 5 6-5q1 14-10 14T6 17M16 12V5l8-2v7M16 11q-5-3-5 1t5-1M24 9q-5-3-5 1t5-1"],
  ["cat", [25.299733,54.681391,12,0,1.42], "Article 13", "Affection is optional.", "The Užupis constitution says a cat must help its owner in trouble. Love is optional.", "M6 18L4 6l8 5a14 14 0 0 1 8 0l8-5-2 12q2 11-10 11T6 18M10 18l2 1m10-1-2 1m-6 3h4l-2 2zM2 21l7 1m-7 4 7-2m21-3-7 1m7 4-7-2"],
  ["beet", [25.29440575,54.67754482,88,0,1.17], "Cold Front", "It’s raining beetroot.", "People dressed as ingredients slid down Bastion Hill at the Pink Soup Fest.", "M5 15q11-10 22 0c0 12-10 10-10 16C15 26 5 27 5 15M16 11Q4 14 6 4q9-2 10 7 0-8 9-9 2 9-9 9M10 17q2-3 5-3"],
  ["cinema", [25.28121171,54.64254846,2,0,1.18], "Final Boarding", "Your flight is delayed by one movie.", "When flights stopped in 2020, the airport apron became a drive-in cinema.", "M6 14h20l-3 16H9zM8 14Q1 8 9 7q2-8 7-2 7-5 8 2 7 1 1 7M12 15l1 14m6 0 1-14"],
  ["love", [25.27932406,54.69234869,19,0,1.29], "Read at 19:03", "The other bank is typing…", "The banks of the Neris have exchanged love notes written in flowers.", "M16 27 5 16C-4 4 12 1 16 10c4-9 20-6 11 6zM10 15h.5m5 0h.5m5 0h.5"],
  ["portal", [25.28745249,54.67895082,-12,0,1.07], "Wrong Side", "Same planet. Different Wi-Fi.", "A round screen in Vilnius lets strangers wave across borders. Its first link was to Lublin.", "M16 3a14 14 0 1 0 .01 0M16 7a10 10 0 1 1-.01 0M10 17q6-10 12 0H10m6 0v5q1 2 3 0"],
  ["film", [25.25473692,54.72461491,-36,0,1.2], "Location Scout", "This neighbourhood has range.", "The apartment blocks of Fabijoniškės played Pripyat in the series Chernobyl.", "M4 14h24v15H4zM4 13 3 7l23-4 1 6zM10 6l-3 6m11-7-3 6m9-7-3 6M4 20h24M11 24h10"],
  ["hop", [25.26652325,54.69144772,-24,0,1.02], "Hop Was Here", "Things just got stranger.", "Lukiškės Prison doubled as a prison in Russia for season four of Stranger Things.", "M5 4h22v26H5zM10 4v26m6-26v26M22 4v26M5 10h22M5 24h22M12 17l4 4 4-4"],
  ["ufo", [25.33747624,54.64504275,-12,0,1.15], "Alien Commuter", "Excuse me, is this going to Stotis?", "In 1996 two police officers reported a UFO near Nemėžis. Nobody checked its ticket.", "M2 17q14-8 28 0-14 8-28 0M9 14a7 7 0 1 1 14 0M9 24l-3 5m10-5v7m7-7 3 5"],
  ["wireless", [25.21631686,54.70465476,28,0,1.29], "Wireless", "Bluetooth connected.", "Locals call trolley poles ūsai — moustaches. Riders remember coasting with them down.", "M11 10 6 2m15 8 5-8M6 25V10h20v15M9 13h14v5H9zM16 25q-5-4-7 0-4 4-7 0 3 9 14 3 11 6 14-3-3 4-7 0-2-4-7 0"],
  ["paint", [25.28213464,54.67187401,62,0,1.24], "Fresh Paint", "Too late. He’s been here.", "The SOLOMON tag was so widespread that someone offered 500 litai to identify the writer.", "M10 9h12l3 5v16H7V14zM7 15h18M12 9V4h7v5M22 4l6-2m-6 4 7 1M14 20l5 2-5 3"],
  ["marina", [25.25599245,54.6989208,165,0,1.24], "Narbuto Marina", "Your bus is now a boat.", "Summer rain flooded T. Narbuto Street badly enough to close it to traffic in 2017.", "M2 28q4-3 7 0t7 0 7 0 7 0M4 23q0-9 9-7-4-11 4-11 6 0 6 6h6l-5 4-4 1q8 6 4 8H7zM18 10h1M9 20q4 4 7 0"],
  ["balloon", [25.27900879,54.64309358,-68,0,1.06], "Airplane Mode", "Flight delayed. Balloon on time.", "Reports of balloons near Vilnius Airport interrupted flights in 2025.", "M16 3C0 3 4 19 16 22 28 19 32 3 16 3M16 22l-2 3h4l-2-3m0 3c-6 3 7 3 0 7M10 12q0-5 5-5"],
  ["pipe", [25.28442779,54.69122957,-42,0,1.0], "Modern Art", "Plumber cancelled. Curator en route.", "The sculpture is called Krantinės arka. Locals call it Vamzdis — the pipe.", "M3 25h5V11h16v14h5V7H3zM4 30q4-3 8 0t8 0 8 0M12 18l8 4m0-4-8 4"],
  ["bat", [25.18975064,54.63142745,-78,0,1.37], "Bat Estate", "1,000 tenants. Zero parking.", "More than a thousand bats spend winter in the old Paneriai railway tunnel.", "M2 7q7 1 11 8l1-6 2 3 3-3 1 6q4-7 10-8l-1 14q-4-5-7 3-4-3-6 6-3-9-6-6-3-8-7-3z"],
  ["rooster", [25.29202249,54.67722083,15,0,1.28], "Front Camera", "Face ID failed.", "In a Vilnius legend, the basilisk met its end when someone held up a mirror.", "M10 28q-6-9 1-13L6 12l5-2q3-8 10-1l4 4-5 1q-2 8 6 3 6 10-6 11zM12 8Q8 0 16 5q6-6 5 4M16 12h1m-3 16v3m5-3v3"],
  ["metro", [25.27793264,54.69566209,-16,0,1.32], "Next Stop, Eventually", "Your train arrives in {years} years.", "Vilnius has debated a metro for decades. This station is still purely imaginary.", "M3 28h26M6 24V9a10 7 0 0 1 20 0v15zM10 19V9l6 6 6-6v10M11 24l-4 6m14-6 4 6"],
];

export const profile = {
  city:'Vilnius', home:'https://thevilnius.com/', heading:'Vilnius Secrets', award:'Honorary Vilnietis', finish:'You officially know too much.',
  storageKey:'vilnius:secrets:v1',
  skyline:'M0 532V502L33 481 68 502V471H84V444H96V472H115V499L186 475 238 494V467L252 458V431L270 420 288 431V458L301 467V497H346V514H382V500L454 462 523 500V525L597 503 645 518V470L654 457 663 470V515L712 489 762 506 797 473 839 502V463H859V406L893 393V467H905V422L941 411V498H978L999 501 1009 424 990 417V399H1014L1018 287H1023L1027 399H1050V417L1031 424 1043 496 1093 465 1140 490 1171 468 1200 480V630H0Z',
  items:catalogue.map(([id,site,title,line,fact,icon],i)=>({
    id,site,title,line,fact,icon,delay:id==='metro',range:id==='hoop'?750:560,
    load:async()=>i<10 ? (await import('./secrets-first.js')).first[id] : (await import('./secrets-second.js')).second[id]
  }))
};
