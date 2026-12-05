import test from 'node:test';
import assert from 'node:assert/strict';
import {loadRatings,rate,examples,preferenceScorer,prefer} from '../src/feedback.mjs';

test('legacy negatives migrate once; duplicate and invalid stored entries are ignored',()=>{
  assert.deepEqual(loadRatings(null,['Old rejection.','Old rejection.','']),[{core:'Old rejection.',vote:-1}]);
  assert.deepEqual(loadRatings([],['Old rejection.']),[]);
  assert.deepEqual(loadRatings([{core:' A ',vote:1},{core:'A',vote:-1},{core:'B',vote:0},null]),[{core:'A',vote:1}]);
});
test('one reversible vote per prompt, changing a vote removes its previous evidence',()=>{
  let ratings=rate([],'  A premise. ',1);
  assert.deepEqual(examples(ratings),{liked:['A premise.'],rejected:[]});
  ratings=rate(ratings,'A premise.',-1);
  assert.deepEqual(examples(ratings),{liked:[],rejected:['A premise.']});
  ratings=rate(ratings,'A premise.',-1);
  assert.deepEqual(ratings,[]);
  assert.deepEqual(rate(ratings,'   ',1),[]);
});
test('feedback generalizes to unseen phrases and cancels conflicting evidence',()=>{
  const like={core:'Dignity became indispensable.',vote:1};
  const dislike={core:'Certainty became indispensable.',vote:-1};
  const score=preferenceScorer([like,dislike]);
  assert.ok(score('The last occasion on which dignity mattered.')>0);
  assert.ok(score('The last occasion on which certainty mattered.')<0);
  assert.equal(score('Indispensable.'),0);
  assert.equal(score('Unfamiliarity.'),0);
  assert.equal(preferenceScorer([])('Dignity.'),0);
});
test('selection exploits preferences but preserves an unbiased exploration path',()=>{
  const candidates=[{core:'The disappearance of certainty.'},{core:'The disappearance of dignity.'}];
  const ratings=[{core:'Dignity became indispensable.',vote:1}];
  assert.equal(prefer(candidates,ratings,()=>0.9),candidates[1]);
  assert.equal(prefer(candidates,ratings,()=>0.1),candidates[0]);
  assert.equal(prefer(candidates,[{core:'Dignity became indispensable.',vote:-1}],()=>0.9),candidates[0]);
});
