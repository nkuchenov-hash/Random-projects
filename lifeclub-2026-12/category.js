const CATEGORY_DEFS={food:[0xf444,'Еда'],chill:[0xf3c5,'Отдых'],game:[0xf451,'Игры'],drive:[0xf849,'Переезд'],speed:[0xf849,'Скорость'],snow:[0xf893,'На снегу'],animals:[0xe052,'Животные'],experience:[0xeb34,'Впечатления'],walk:[0xf088,'Прогулки'],home:[0xf481,'Сборы и заселение']};
function rowCategory(r){
  if(r.type==='trip')return 'drive';
  if(r.a)return ({'Еда':'food','Отдых':'chill','Игры':'game','Скорость':'speed','На снегу':'snow','Животные':'animals','Впечатления':'experience','Прогулки':'walk'})[r.a.cat]||'experience';
  if(/обед|ужин|завтрак|шашлык/i.test(r.name))return 'food';
  if(/фильм|игр/i.test(r.name))return 'game';
  if(r.type==='wait'||/отдых|сауна|чилл|свободное/i.test(r.name))return 'chill';
  return 'home';
}
function categoryIcon(cat){const [glyph,name]=CATEGORY_DEFS[cat];return '<span class="cat-icon" aria-hidden="true" title="'+name+'">'+String.fromCodePoint(glyph)+'</span>'}
