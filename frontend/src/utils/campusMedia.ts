// Presentation metadata only. Never used by eligibility or ranking.
export const campusMedia = [
  {
    "key": "monash",
    "name": "Monash University",
    "short": "Monash",
    "aliases": [
      "Monash University"
    ],
    "file": "Woodside Building for Technology and Design, Monash University, Clayton campus.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Woodside_Building_for_Technology_and_Design%2C_Monash_University%2C_Clayton_campus.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/0/03/Woodside_Building_for_Technology_and_Design%2C_Monash_University%2C_Clayton_campus.jpg",
    "author": "Monash Information Technology",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "color": "#163b70"
  },
  {
    "key": "unsw",
    "name": "UNSW Sydney",
    "short": "UNSW",
    "aliases": [
      "UNSW Sydney",
      "University of New South Wales",
      "The University of New South Wales",
      "University of New South Wales (UNSW)"
    ],
    "file": "Old Main Building UNSW 2025-01-05.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Old_Main_Building_UNSW_2025-01-05.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/1/1c/Old_Main_Building_UNSW_2025-01-05.jpg",
    "author": "FlyingKoala",
    "license": "CC BY 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by/4.0/",
    "color": "#735610"
  },
  {
    "key": "griffith",
    "name": "Griffith University",
    "short": "Griffith",
    "aliases": [
      "Griffith University"
    ],
    "file": "Griffith University.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Griffith_University.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/b/b4/Griffith_University.jpg",
    "author": "www.brisbaneishome.com",
    "license": "CC BY-SA 2.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/2.0/",
    "color": "#9c2436"
  },
  {
    "key": "deakin",
    "name": "Deakin University",
    "short": "Deakin",
    "aliases": [
      "Deakin University"
    ],
    "file": "Deakin University's Building BC.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Deakin_University%27s_Building_BC.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/5/59/Deakin_University%27s_Building_BC.jpg",
    "author": "Bob T",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "color": "#12666c"
  },
  {
    "key": "bristol",
    "name": "University of Bristol",
    "short": "Bristol",
    "aliases": [
      "University of Bristol"
    ],
    "file": "Bristol University Wills Memorial Building.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Bristol_University_Wills_Memorial_Building.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/1/10/Bristol_University_Wills_Memorial_Building.jpg",
    "author": "Klafubra",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "color": "#8b354b"
  },
  {
    "key": "maastricht",
    "name": "Maastricht University",
    "short": "Maastricht",
    "aliases": [
      "Maastricht University"
    ],
    "file": "University building.JPG",
    "source": "https://commons.wikimedia.org/wiki/File:University_building.JPG",
    "original": "https://upload.wikimedia.org/wikipedia/commons/3/3a/University_building.JPG",
    "author": "Mark Ahsmann",
    "license": "CC BY-SA 3.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/3.0/",
    "color": "#194e78"
  },
  {
    "key": "oxford",
    "name": "University of Oxford",
    "short": "Oxford",
    "aliases": [
      "University of Oxford",
      "Oxford University"
    ],
    "file": "Radcliffe Camera, Oxford.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:Radcliffe_Camera%2C_Oxford.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/3/3d/Radcliffe_Camera%2C_Oxford.jpg",
    "author": "Mike Peel",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "color": "#253a67"
  },
  {
    "key": "nus",
    "name": "National University of Singapore",
    "short": "NUS",
    "aliases": [
      "National University of Singapore"
    ],
    "file": "University Town Skyline from Northwest Kent Ridge Campus, National University of Singapore, February 2020.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:University_Town_Skyline_from_Northwest_Kent_Ridge_Campus%2C_National_University_of_Singapore%2C_February_2020.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/7/7b/University_Town_Skyline_from_Northwest_Kent_Ridge_Campus%2C_National_University_of_Singapore%2C_February_2020.jpg",
    "author": "Joshua Rommel Hayag Vargas",
    "license": "CC BY-SA 4.0",
    "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/",
    "color": "#a74b19"
  },
  {
    "key": "melbourne",
    "name": "University of Melbourne",
    "short": "Melbourne",
    "aliases": [
      "University of Melbourne",
      "The University of Melbourne"
    ],
    "file": "University of Melbourne, Old Arts Building.jpg",
    "source": "https://commons.wikimedia.org/wiki/File:University_of_Melbourne%2C_Old_Arts_Building.jpg",
    "original": "https://upload.wikimedia.org/wikipedia/commons/7/7d/University_of_Melbourne%2C_Old_Arts_Building.jpg",
    "author": "Unknown author (Pixabay)",
    "license": "CC0 1.0",
    "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
    "color": "#263b66"
  }
] as const;

export type CampusMedia = (typeof campusMedia)[number];
export function resolveCampus(record: { university?: string; provider?: string }): CampusMedia | undefined {
  const name = (record.university?.trim() || record.provider?.trim() || "").toLowerCase();
  return campusMedia.find(campus => campus.aliases.some(alias => alias.toLowerCase() === name));
}
