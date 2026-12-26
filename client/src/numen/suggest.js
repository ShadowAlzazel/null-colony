// A true form to start from, for someone with none in mind: 8,000 lines, each one a small picture.
const WHO = [
  "A lamp", "A small boat", "An open window", "A red thread", "A stone bridge", "A paper crane", "An old key", "A bronze bell",
  "A sparrow", "A slow river", "A fig tree", "A clay cup", "A white moth", "A mosaic fox", "A fallen star", "A quiet door",
  "A candle", "A blue tile", "A long shadow", "A wild olive",
];
const HOW = [
  "still warm", "kept lit", "half asleep", "humming low", "facing east", "waiting for rain", "older than its name", "learning to listen",
  "dusted with gold", "leaning on the wind", "counting the hours", "remembering snow", "turned to the sea", "unafraid of dark",
  "holding its breath", "mended twice", "awake before dawn", "carrying a song", "wet with morning", "almost home",
];
const WHERE = [
  "where the road ends", "under the aqueduct", "beside the last house", "above the green hills", "in an empty theatre",
  "at the edge of the map", "between two winters", "on the seventh step", "behind the waterfall", "in the garden of bees",
  "at the foot of the wall", "past the salt fields", "in the house of glass", "on the night ferry", "below the evening star",
  "in a city of paper", "by the unlit fire", "at the turn of the tide", "over the sleeping market", "among the broken columns",
];

const one = (list) => list[Math.floor(Math.random() * list.length)];

export const suggest = () => `${one(WHO)}, ${one(HOW)}, ${one(WHERE)}`;
