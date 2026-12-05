// @hereliesaz/otherwise: the otherwise engine. Compiled Kotlin ranking and prompt builders, plus the PWA's selection and feedback layer.
export * from '../engine/index.mjs';
export { ASSOCIATION_KEY, associationHistory, rememberAssociation, selectAssociation, nextAssociation, parseRanked } from './selection.mjs';
export { RATING_KEY, MAX_RATINGS, loadRatings, rate, examples, preferenceScorer, prefer } from './feedback.mjs';
export { dataPath, dataText } from './data.mjs';
