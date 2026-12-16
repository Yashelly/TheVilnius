# Vilnius building queue · second batch

On December 5, 2026 the team reviewed the three corridor candidates and six district candidates that followed the first batch. Four sites received individual models. The other five retain their mapped uses. The inventory preserves the eighteen decisions from both batches and generates the next suggestions from the remaining candidates.

| Game area and camera | What to look for |
| --- | --- |
| `pilot` · Energy and Technology Museum | Three cadastral buildings make up the former power station. The generating hall has tall glazed bays. The tower of the administration wing carries Electra and her lamp. |
| `pilot` · Green House | The Holocaust exhibition occupies a green timber house at Pamėnkalnio 12. White window casings and a raised porch identify the entrance. |
| `ozo-arena` · Arena Vilnius | Five mapped entrance groups, glazed lower levels and a pale parapet screen face the public approach at Ozo 14. |
| `gariunai` · Gariūnai Market Hall | The two-storey hall occupies part of the larger trading site. Green entrance hoods and yellow external stairs flank the roof parking deck. |

Run `npm --prefix game run build`, then `./city build AREA` and `./city preview AREA` for one of the three area IDs above. Choose the camera by name. Selecting the model opens its reconstruction evidence and estimated dimensions.

## Five sites retained as context

- The flower market point on A. Vienuolio Street records a trading place near the opera. The archive documents kiosks, while the point gives no current stall footprint. [Central sites and sources](references/queue-two-corridor.md)
- Antakalnio turgus is a neighbourhood market at Antakalnio 77. The available tenant and map records establish its use. A distinctive exterior remains undocumented. [Market references](references/queue-two-north.md)
- Elektrinių traukinių depas-1 is a passenger halt in the LTG timetable. The maintenance buildings occupy a separate site. [Stop identity](references/queue-two-north.md)
- The flea market is a recurring Sunday event on the forecourt at the Akropolis shopping centre. [Market operator and location](references/queue-two-west.md)
- FM Perkūnas uses two covered training pitches. The source polygon records one sports site. The outlines and roof profiles of both pitches remain unresolved. [Sports site review](references/queue-two-west.md)

At Gariūnai the municipal lidar index returned no tiles. The scene uses the Mapzen Skadi elevation grid. Local steps and kerbs are finer than that grid, and the parking deck height is estimated. Each scene includes its source manifest. [Terrain and market references](references/queue-two-west.md)

## Game verification

The three model areas and the Riverside East control produced identical scene and source files in ordinary and offline builds. Each of the four cameras opened on desktop and at 390 × 844. Selecting each exterior opened the matching reconstruction record. The final browser run reported zero console errors, page errors or external requests. The two central cameras were moved after the first visual review so that trees leave the entrance steps and Electra tower visible.

| Verified area | Scene SHA-256 |
| --- | --- |
| gariunai | `a7c4c42d146906a1018b905af896b4944a8f87783d69e656f9903380d7d5ba3e` |
| neighbor | `bca575d283cccead4212af5e99e8222a0d897e1f73ccff5cc270dd4e8cc864c1` |
| ozo-arena | `70717111efb9cfc408adaa3e10fadc4ac912b92b5b8dac52a03941a790ebac25` |
| pilot | `d464d34decbabee80383ee8b9d166ca3ab64926337e8e5db5c7cd3e2e8da4cf6` |
