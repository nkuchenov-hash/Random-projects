const CATEGORY_DEFS={food:[0xf448,'Еда'],chill:[0xf3c5,'Отдых'],game:[0xf455,'Игры'],drive:[0xf861,'Переезд'],speed:[0xf4d2,'Скорость'],snow:[0xf8ab,'На снегу'],animals:[0xf0801,'Животные'],experience:[0xeb3d,'Впечатления'],walk:[0xf088,'Прогулки'],home:[0xf488,'Сборы и заселение']};
function rowCategory(r){
  if(r.type==='trip')return 'drive';
  if(r.a)return ({'Еда':'food','Отдых':'chill','Игры':'game','Скорость':'speed','На снегу':'snow','Животные':'animals','Впечатления':'experience','Прогулки':'walk'})[r.a.cat]||'experience';
  if(/обед|ужин|завтрак|шашлык/i.test(r.name))return 'food';
  if(/фильм|игр/i.test(r.name))return 'game';
  if(r.type==='wait'||/отдых|сауна|чилл|свободное/i.test(r.name))return 'chill';
  return 'home';
}
function categoryIcon(cat){const [glyph,name]=CATEGORY_DEFS[cat];return '<span class="cat-icon" aria-hidden="true" title="'+name+'">'+String.fromCodePoint(glyph)+'</span>'}
