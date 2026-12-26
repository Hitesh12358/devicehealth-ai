const fs=require('fs'),assert=require('assert');
const dom={},document={getElementById:id=>dom[id]??={}},window={scrollTo(){}};
eval(['dist/data.js','dist/app.js'].map(x=>fs.readFileSync(x,'utf8')).join('\n')+`
assert.equal(fleet.length,24);assert.equal(alerts().length,5);
for(let n=0;n<=32;n++){seek(n);assert(!el('screen').innerHTML.includes('NaN'))}
seek(24);assert.equal(category(0),'Normal');seek(29);assert.equal(category(0),'Unusual');seek(32);assert.equal(category(0),'Memory');
draft();draft();assert.equal(tickets.length,1);removeDraft(0);assert.equal(tickets.length,0);
go(1);filter='Laptop';assert.equal(filtered().length,16);filter='Needs review';assert.equal(filtered().length,5);
[4,75,60,65,70].forEach((v,i)=>Object.assign(el('a'+i),{value:String(v),validity:{valid:true}}));go(2);assert(el('results').innerHTML.includes('£76.50'));el('a4').value='20';calculate();assert(el('results').innerHTML.includes('£21.00'));console.log('Passed');
`)
