/** Local, reversible preference evidence. Bookmarks are deliberately not training labels. */
export const RATING_KEY = 'otherwise.ratings';
export const MAX_RATINGS = 1000;

/** Normalize persisted data and migrate only explicit legacy negative feedback.
 * An existing empty list is intentional: do not resurrect cleared votes.
 */
export function loadRatings(saved, legacyRejected=[]){
  const records=Array.isArray(saved)?saved:Array.isArray(legacyRejected)?legacyRejected.map(core=>({core,vote:-1})):[];
  const seen=new Set(), result=[];
  for(const row of records){
    if(typeof row?.core!=='string'||![-1,1].includes(row.vote))continue;
    const core=row.core.trim();
    if(!core||seen.has(core))continue;
    seen.add(core);result.push({core,vote:row.vote});
    if(result.length===MAX_RATINGS)break;
  }
  return result;
}

/** One current vote per exact trimmed premise; repeat the same vote to clear it. */
export function rate(ratings, text, vote){
  const core=text.trim();
  if(!core||![-1,1].includes(vote))return ratings;
  const previous=ratings.find(row=>row.core===core);
  const rest=ratings.filter(row=>row.core!==core);
  return previous?.vote===vote?rest:[{core,vote},...rest].slice(0,MAX_RATINGS);
}

/** Return explicit examples in most-recent-first order. */
export function examples(ratings){
  return {
    liked:ratings.filter(row=>row.vote===1).map(row=>row.core),
    rejected:ratings.filter(row=>row.vote===-1).map(row=>row.core),
  };
}

// Function words contribute little evidence about conceptual preference.
const STOP=new Set('the a an and or of to in on at by for from with without that this those these it its is was were be been being had has have as but not no nor all any one some what when where why how which who whose would could should can may might will than then once after before while only there so too very'.split(' '));
function features(text){
  const words=(text.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]).filter(word=>word.length>2&&!STOP.has(word));
  return new Set([...words.map(word=>'w:'+word),...words.slice(1).map((word,i)=>'p:'+words[i]+' '+word)]);
}

/** Learn a smoothed signed association for each word/phrase from unique rated premises.
 * Recompute from current votes, so changing/clearing a vote also removes its influence.
 * Unseen features have zero preference. This is a lexical heuristic, not semantic embeddings.
 */
export function preferenceScorer(ratings){
  const counts=new Map();
  for(const {core,vote} of ratings){
    for(const feature of features(core)){
      const entry=counts.get(feature)||{sum:0,count:0};
      entry.sum+=vote;entry.count++;
      counts.set(feature,entry);
    }
  }
  return core=>{
    const keys=features(core);
    let score=0;
    for(const key of keys){
      const entry=counts.get(key);
      if(entry)score+=entry.sum/(entry.count+2);
    }
    return keys.size?score/keys.size:0;
  };
}

/** Retain unbiased exploration and random tie-breaking; every candidate remains eligible.
 * Caller supplies distinct, already validated grammar candidates.
 */
export function prefer(candidates, ratings, rng=Math.random){
  if(!ratings.length||candidates.length===1||rng()<0.2)return candidates[0];
  const score=preferenceScorer(ratings);
  let best=candidates[0],bestScore=score(best.core),ties=1;
  for(const candidate of candidates.slice(1)){
    const value=score(candidate.core);
    if(value>bestScore){best=candidate;bestScore=value;ties=1;}
    else if(value===bestScore&&rng()<1/++ties)best=candidate;
  }
  return best;
}
