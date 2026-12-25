// One picture for each place, saying what it is for: the same paper, hills and single deep red, and one
// thing in front of them. A place's name sets its hills, trees and poppies, so no two are alike.
// Returned as SVG text: the window draws it, and scripts/share-images.mjs turns it into link previews.
import { arch } from "./shapes.js";

const SCENES = {
  hotel: "A lit lantern hanging over a road",
  exchange: "An arch waiting for its last stone",
  office: "A bronze door shut with a red seal",
  workshop: "An anvil at sunrise",
  building: "A small house on a hill",
  colony: "A road to a city under a red sun",
  concierge: "An oil lamp burning over a stack of tablets, at night",
};
export const sceneOf = (kind) => (kind in SCENES ? kind : "building");
export const wordsFor = (kind) => SCENES[sceneOf(kind)];

const DAY = { sky: ["#fcf8ee", "#f3e6cd"], far: ["#e6dcc0", "#d8ccab"], mid: ["#d3c9a3", "#b9b487"], near: ["#a9a87c", "#7c8058"], tree: ["#6f7552", "#3e432e"], road: ["#fbf3df", "#e7d5b0"] };
const NIGHT = { sky: ["#1d1715", "#463029"], far: ["#4a3a33", "#3b2e29"], mid: ["#39302a", "#2a231f"], near: ["#251e1b", "#15110f"], tree: ["#1f1a17", "#0e0b0a"], road: ["#5a463a", "#33271f"] };

function seeded(text) {
  let state = 2166136261;
  for (const letter of text) state = Math.imul(state ^ letter.charCodeAt(0), 16777619);
  return (from, to) => {
    state = (Math.imul(state, 1103515245) + 12345) & 0x7fffffff;
    return from + ((state >> 8) / 0x7fffff) * (to - from);
  };
}

const n = (value) => Math.round(value * 10) / 10;
const cypress = (x, y, h, fill) => `<path transform="translate(${n(x)} ${n(y - h)}) scale(${n(h) / 160})" d="M20 0C32 40 38 90 32 132 30 142 24 143 23 143V160H18V143C12 143 9 140 8 132 2 90 8 40 20 0Z" fill="${fill}"/>`;

// What stands in front. Every piece keeps to the middle 420 units, so a tall crop still shows all of it.
const FRONT = {
  hotel: (p) => `
    <path d="M600-10V118" stroke="#2a1c16" stroke-width="5"/><circle cx="600" cy="126" r="11" fill="none" stroke="#2a1c16" stroke-width="5"/>
    <circle cx="600" cy="270" r="190" fill="${p("glow")}" class="light"/>
    <path d="M600 134C636 144 662 166 670 194H530C538 166 564 144 600 134Z" fill="${p("dark")}"/><path d="M522 194H678V208H522Z" fill="${p("bronze")}"/>
    <path d="M538 208H662L650 350H550Z" fill="${p("lamp")}"/>
    <path d="M538 208H546L558 350H550ZM662 208H654L642 350H650ZM596 208H604V350H596ZM541 262H659V269H541Z" fill="#2a1c16"/>
    <path class="light" d="M600 232C622 262 620 292 600 306 580 292 578 262 600 232Z" fill="#fffbea"/>
    <path d="M536 350H664V364H536ZM556 364H644L626 384H574Z" fill="${p("dark")}"/><circle cx="600" cy="394" r="8" fill="#2a1c16"/>`,
  exchange: (p) => `
    <path d="M404 560V262A196 196 0 0 1 574 68L584 158A108 108 0 0 0 494 264V560ZM796 560V262A196 196 0 0 0 626 68L616 158A108 108 0 0 1 706 264V560Z" fill="${p("stone")}"/>
    <path d="M706 560V264A108 108 0 0 0 690 208L704 200A124 124 0 0 1 722 264V560Z" fill="#8a6b45" opacity=".45"/>
    <path d="M404 330H494M404 410H494M404 490H494M706 330H796M706 410H796M706 490H796M410 220L500 236M446 142L520 192M506 90L552 168M790 220L700 236M754 142L680 192M694 90L648 168" stroke="#8a6b45" stroke-width="4" opacity=".7"/>
    <path d="M388 556H510V580H388ZM690 556H812V580H690Z" fill="${p("stone")}"/>
    <path d="M600-10V14M600 14L574 40M600 14L626 40" stroke="#2a1c16" stroke-width="4" fill="none"/>
    <path d="M570 38H630L617 116H583Z" fill="${p("red")}"/><path d="M570 38H592L594 116H583Z" fill="#ffe9cf" opacity=".28"/>`,
  office: (p) => `
    <path d="${arch(430, 66, 340, 506)}" fill="${p("stone")}"/><path d="${arch(456, 92, 288, 480)}" fill="#8a6b45" opacity=".5"/>
    <path d="${arch(468, 104, 264, 468)}" fill="${p("bronze")}"/>
    <path d="M600 104V572" stroke="#1c140f" stroke-width="6"/>
    <path d="M492 400H580V548H492ZM620 400H708V548H620ZM580 158V250H496A106 106 0 0 1 580 158ZM620 158V250H704A106 106 0 0 0 620 158Z" fill="none" stroke="#e6cf9f" stroke-width="3" opacity=".55"/>
    ${[488, 712].map((x) => [290, 325, 360].map((y) => `<circle cx="${x}" cy="${y}" r="5" fill="#e6cf9f" opacity=".8"/>`).join("")).join("")}
    <path d="M468 318H732V332H468Z" fill="#2a1c16"/>
    <path d="M600 252C622 246 634 258 648 268 668 276 672 296 674 318 680 340 664 356 654 370 640 390 620 392 600 396 578 398 562 384 548 372 530 360 526 340 526 322 526 298 536 282 552 270 566 256 580 250 600 252Z" fill="${p("red")}"/>
    <circle cx="600" cy="323" r="48" fill="none" stroke="#ffd9bd" stroke-width="4" opacity=".5"/><path d="M582 346V300L618 346V300" fill="none" stroke="#ffd9bd" stroke-width="7" opacity=".7"/>
    <path d="M400 568H800V596H400ZM376 594H824V640H376Z" fill="${p("stone")}"/>`,
  workshop: (p) => `
    <path d="M520 470H680L700 640H500Z" fill="${p("dark")}"/><path d="M520 470H680L682 488H518Z" fill="#8a6b45"/>
    <path d="M420 318C470 316 500 300 506 292H748V336C706 340 676 358 666 396 664 424 682 440 706 448V472H494V448C520 440 536 424 534 396 526 368 480 356 420 318Z" fill="${p("iron")}"/>
    <path d="M506 292H748V303H500Z" fill="#cdb893"/>
    <path d="M628 214 654 288H620Z" fill="${p("red")}"/><circle cx="634" cy="284" r="90" fill="${p("glow")}" class="light"/>
    <path d="M634 276L600 196M634 276L548 226M634 276L700 190M634 276L744 236M634 276L660 168" stroke="#fff3cf" stroke-width="4" stroke-linecap="round" stroke-dasharray="4 26"/>`,
  building: (p) => `
    <path d="M478 560V340H640V560Z" fill="${p("stone")}"/><path d="M640 560V340H728V560Z" fill="#a58a62"/>
    <path d="M452 348 550 256H708L754 348Z" fill="${p("clay")}"/><path d="M640 348 708 256 754 348Z" fill="#3a0d0b" opacity=".4"/>
    <path d="${arch(530, 440, 58, 120)}" fill="${p("dark")}"/><path d="${arch(494, 380, 24, 38)}${arch(600, 380, 24, 38)}${arch(672, 390, 24, 38)}" fill="${p("lamp")}"/>`,
  colony: (p) => `
    <path d="M400 470V372H440V340H520V372H560V470ZM560 470V318H646V470ZM646 470V360H700V332H764V360H800V470Z" fill="${p("stone")}"/>
    <path d="M520 372H560V470H520ZM622 318H646V470H622ZM764 360H800V470H764Z" fill="#a58a62"/>
    <path d="M432 342 480 314 528 342ZM548 320 603 274 658 320ZM692 334 732 308 772 334Z" fill="${p("red")}"/>
    <path d="${arch(588, 392, 32, 78)}${arch(456, 420, 24, 50)}${arch(716, 416, 24, 54)}" fill="${p("dark")}"/>
    <path d="${[418, 494, 536, 664, 688, 750, 776].map((x) => arch(x, 390, 11, 20)).join("")}" fill="${p("lamp")}"/>`,
  concierge: (p) => `
    <path d="M428 520H772V556H428ZM446 484H752V520H446ZM470 450H736V484H470Z" fill="${p("stone")}"/>
    <path d="M428 548H772V556H428ZM446 512H752V520H446ZM470 476H736V484H470Z" fill="#5b4028" opacity=".6"/>
    <path d="M700 520V600M714 520V588" stroke="#b5372a" stroke-width="8"/>
    <circle cx="452" cy="318" r="210" fill="${p("glow")}" class="light"/>
    <path d="M440 372C452 362 474 366 500 378 540 352 640 350 678 384 700 366 740 372 738 402 736 428 704 430 684 418 664 446 618 450 590 450 536 450 492 428 470 398 456 396 440 388 440 372ZM700 392C700 412 722 412 722 398 722 386 706 384 700 392Z" fill="${p("clay")}" fill-rule="evenodd"/>
    <path d="M556 362C580 354 616 354 640 364 616 374 580 374 556 362Z" fill="#3a140e"/>
    <path class="light" d="M452 372C424 342 440 316 456 282 474 320 484 344 452 372Z" fill="#ffe3a0"/><path class="light" d="M454 368C442 352 446 336 456 320 464 340 468 354 454 368Z" fill="#fffbea"/>`,
};

export function emblem(kind, name = "", id = "emblem") {
  const scene = sceneOf(kind), night = scene === "concierge", tone = night ? NIGHT : DAY;
  const pick = seeded(`${scene}:${name}`), p = (part) => `url(#${id}-${part})`;
  const fade = (part, [from, to]) => `<linearGradient id="${id}-${part}" x1="0" y1="0" x2=".3" y2="1"><stop offset="0" stop-color="${from}"/><stop offset="1" stop-color="${to}"/></linearGradient>`;
  const orb = (part, stops) => `<radialGradient id="${id}-${part}" cx=".4" cy=".32" r=".8">${stops}</radialGradient>`;

  const sun = { x: 600 + pick(-46, 46), y: pick(228, 262), r: pick(168, 196) };
  // Low enough to stand in the arch, so its red last stone is seen against the sky.
  if (scene === "exchange") Object.assign(sun, { x: 600, y: 350, r: 150 });
  const [a, b, c, d] = [pick(-34, 34), pick(-34, 34), pick(-30, 30), pick(-30, 30)];
  const trees = [[pick(300, 372), 470, pick(110, 160)], [pick(836, 900), 476, pick(120, 176)], [pick(180, 260), 500, pick(120, 190)], [pick(960, 1060), 500, pick(120, 190)]];
  const poppies = Array.from({ length: 34 }, () => {
    const y = pick(520, 622);
    return `<circle cx="${n(pick(20, 1180))}" cy="${n(y)}" r="${n((y - 480) / 26)}"/>`;
  }).join("");

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
    <defs>${["sky", "far", "mid", "near", "tree", "road"].map((part) => fade(part, tone[part])).join("")}
      ${fade("stone", ["#fffaec", "#d2b98d"])}${fade("dark", ["#4a3227", "#1d130f"])}${fade("bronze", ["#7d6a4a", "#2f261b"])}${fade("iron", ["#6b5f55", "#241c18"])}${fade("clay", ["#d1674a", "#7b1e1a"])}${fade("lamp", ["#ffd98c", "#fff4d2"])}
      ${orb("red", '<stop offset="0" stop-color="#c2402f"/><stop offset=".5" stop-color="#93231d"/><stop offset="1" stop-color="#631310"/>')}
      <radialGradient id="${id}-glow"><stop offset="0" stop-color="#ffe2a0" stop-opacity=".85"/><stop offset=".5" stop-color="#ffcf80" stop-opacity=".25"/><stop offset="1" stop-color="#ffcf80" stop-opacity="0"/></radialGradient>
      <linearGradient id="${id}-mist" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${tone.sky[1]}" stop-opacity="0"/><stop offset="1" stop-color="${tone.sky[1]}" stop-opacity=".8"/></linearGradient>
    </defs>
    <rect width="1200" height="630" fill="${p("sky")}"/>
    ${scene === "office" ? "" : `<circle cx="${n(sun.x + (night ? 90 : 0))}" cy="${n(sun.y - (night ? 70 : 0))}" r="${n(night ? 96 : sun.r)}" fill="${p("red")}"/>`}
    <path d="M0 ${n(400 + a)}C200 ${n(330 + b)} 380 ${n(350 + c)} 600 ${n(410 + a)} 820 ${n(440 + d)} 980 ${n(330 + a)} 1200 ${n(360 + b)}V630H0Z" fill="${p("far")}"/>
    <rect y="300" width="1200" height="170" fill="${p("mist")}"/>
    <path d="M0 ${n(470 + c)}C240 ${n(400 + d)} 420 ${n(452 + a)} 640 464 860 476 1010 ${n(420 + b)} 1200 ${n(440 + c)}V630H0Z" fill="${p("mid")}"/>
    ${trees.map(([x, y, h]) => cypress(x, y, h, p("tree"))).join("")}
    <path d="M0 ${n(545 + b / 2)}C260 505 460 508 640 512 840 516 1000 ${n(520 + d / 2)} 1200 ${n(505 + a / 2)}V630H0Z" fill="${p("near")}"/>
    <path d="M590 466C640 482 560 496 590 512 640 536 520 566 440 640H780C700 586 690 548 626 512 600 496 660 482 606 466Z" fill="${p("road")}"/>
    <g fill="#a3281f"${night ? ' opacity=".55"' : ""}>${poppies}</g>
    ${FRONT[scene](p)}
  </svg>`;
}
