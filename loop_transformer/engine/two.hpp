// Part of `struct Work` in hands_work.cpp. A SECOND ONE HELPS with what is too heavy or too wide for one body.
// He has the same body, hands and laws: who is meant by `body`, `hands` and what belongs to them is exchanged while it is his turn. He has no will of his own:
// he comes when one body cannot do it, takes the other end, goes along, holds until screws do, and goes back to where he stood.
 struct Person {
  Build is;Body body,home;Hand hands[2];double swing[2]{},swing_to[2]{},idle[2]={0,0},held_time=0;Palm palm[2];Pose closed_at[2],still_at[2];Thing closed_on[2];bool thumb_late[2]={false,false},flat_=false,quick=false,leaves=false;
  std::deque<Task> todo;std::vector<Task> soon;std::map<int,Pose> held_from,held_to;V gaze{0,1,0};int swung=0;};
 std::unique_ptr<Person> mate;
 bool as_other=false;                                     // whether it is the other one's turn just now
 void change(){as_other=!as_other;Person& o=*mate;std::swap(is,o.is);std::swap(body,o.body);std::swap(hands,o.hands);std::swap(swing,o.swing);std::swap(swing_to,o.swing_to);std::swap(idle,o.idle);std::swap(held_time,o.held_time);std::swap(palm,o.palm);
  std::swap(closed_at,o.closed_at);std::swap(still_at,o.still_at);std::swap(closed_on,o.closed_on);std::swap(thumb_late,o.thumb_late);std::swap(flat_,o.flat_);std::swap(quick,o.quick);std::swap(todo,o.todo);std::swap(soon,o.soon);
  std::swap(held_from,o.held_from);std::swap(held_to,o.held_to);std::swap(gaze,o.gaze);std::swap(swung,o.swung);}
 struct Other {Work& w;std::vector<Task> soon;explicit Other(Work& w_):w(w_){w.change();}~Other(){w.change();}};
 void second(double tall,double kilos,const Body& at){mate=std::make_unique<Person>();Person& p=*mate;p.is=Build{tall,kilos};p.body=at;p.body.high=p.is.stands;p.home=p.body;const Other his(*this);for(int h=0;h<2;h++){hands[h].x=frame(body)*rest(h);hands[h].grip=soft_hand();}}
 bool he_has(Thing t)const{return mate&&(mate->hands[0].holds==t||mate->hands[1].holds==t);}
 bool i_have(Thing t)const{return hands[0].holds==t||hands[1].holds==t;}
 bool both_have(Thing t)const{return he_has(t)&&i_have(t);}
 int called=-1,call_why=0;                                 // what he is asked to come for, for whoever tells it
 void calls(Thing t,int why){called=t.i;call_why=why;}
 int shared=-1;                                          // the part that each holds at his end: its weight pulls straight down on the arms and does not tip over in the wrists
 // LONG THOUGHTS. Where both can stand, and which way they can go with it, takes longer to find than one step of the picture lasts. So a search that is wrapped in `slowly`
 // keeps what it has found (`once`), breaks off when this step has done its share, and goes on in the next one from where all stood when it began: it finds what it would have found at once.
 struct Later {};
 struct Thought {std::vector<std::pair<int,std::shared_ptr<void>>> known;std::size_t next=0;bool begun=false;Body me,him;Hand mine[2],his[2];};
 mutable Thought* thinks=nullptr;mutable int spent=0;
 struct As_they_are {Work& w;Body me,him;Hand mine[2],his[2];explicit As_they_are(Work& w_):w(w_),me(w_.body),him(w_.mate->body){for(int h=0;h<2;h++){mine[h]=w.hands[h];his[h]=w.mate->hands[h];}}
  ~As_they_are(){w.body=me;w.mate->body=him;for(int h=0;h<2;h++){w.hands[h]=mine[h];w.mate->hands[h]=his[h];}}};
 struct Laid {Work& w;Thing t;Pose was;Laid(Work& w_,Thing t_,const Pose& p):w(w_),t(t_),was(w_.pose(t_)){w.put_at(t,p);}~Laid(){w.put_at(t,was);}};      // as if it lay there
 template<class F> auto once(int what,int weight,F f)const->decltype(f()){using R=decltype(f());Thought* s=thinks;if(!s)return f();
  if(s->next<s->known.size()){const auto& k=s->known[s->next];if(k.first==what){s->next++;return *static_cast<const R*>(k.second.get());}s->known.resize(s->next);}      // something else came of it than before: from here anew
  if(spent&&spent+weight>share)throw Later{};thinks=nullptr;auto r=std::make_shared<R>(f());thinks=s;spent+=weight;s->known.push_back({what,r});s->next++;return *r;}
 int share=24;double share_at=-1;                          // of these findings in one thirtieth of a second, by their weight: about ms; and since when
 Task slowly(Task f){auto s=std::make_shared<Thought>();return [this,f,s](double dt)->int{if(!mate||thinks)return f(dt);std::optional<As_they_are> now_;
   if(s->begun){now_.emplace(*this);body=s->me;mate->body=s->him;for(int h=0;h<2;h++){hands[h]=s->mine[h];mate->hands[h]=s->his[h];}}
   else{s->begun=true;s->me=body;s->him=mate->body;for(int h=0;h<2;h++){s->mine[h]=hands[h];s->his[h]=mate->hands[h];}}
   s->next=0;thinks=s.get();int r=0;try{r=f(dt);s->begun=false;s->known.clear();}catch(const Later&){body=s->me;mate->body=s->him;for(int h=0;h<2;h++){hands[h]=s->mine[h];mate->hands[h]=s->his[h];}bulk.clear();balls.clear();see.reset();soon.clear();}thinks=nullptr;return r;};}
 double lifts()const{return (is.heft+(mate?mate->is.heft:0))/9.81;}           // kg, together
 // Whether it is time to let go of it: a screw is down to its head, or it cannot fall. One that has only caught its thread may have to come out again.
 bool safe(int i)const{if(const int b=base(i);b>=0&&parts[b].where==lying)return true;for(int j:parts[i].screws){const Screw& s=screws[j];if(s.onto!=i&&tight(s)&&s.t->turns>s.t->seat-1)return true;}return !holder(i)&&hangs(i);}
 // His turn in this moment. What stops him stops both.
 void his_turn(double dt){
  if(!mate)return;Person& p=*mate;const Thing t=p.hands[0].holds;if(p.todo.empty()&&!p.hands[0].holds&&!p.hands[1].holds&&std::hypot(p.body.x-p.home.x,p.body.z-p.home.z)<.01)return;
  if(todo.empty()&&he_is_left_with(t)&&p.todo.empty())he_lays(t,pose(t).at(whole(t.i).middle)-V{2.6,0,2.6},pose(t).at(whole(t.i).middle)+V{2.6,0,2.6},0,false);
  if(p.todo.empty()&&p.leaves&&(!t||t.kind!=part||(attached(t.i)&&safe(t.i))))he_goes();
  const int n=note;const Thing w=who;const double v=value;bool failed=false;
  {const Other his(*this);const Pose was[2]={hands[0].x,hands[1].x};if(!todo.empty()){note=none;at_pace(dt);failed=note!=none&&todo.empty()&&stopped;}stopped=false;hold_on();arms();ease_wrists(dt,was);close_again();elbows(dt);}
  if(failed&&!may_fail){todo.clear();soon.clear();}else{note=n;who=w;value=v;}}
 // He alone holds it, off the car: my way to the other end did not work out. Then he is the one who lays it down.
 bool he_is_left_with(Thing t)const{return mate&&t.kind==part&&!attached(t.i)&&he_has(t)&&!i_have(t);}
 void he_lays(Thing t,V lo,V hi,double y,bool over){mate->leaves=false;shared=-1;const Other his(*this);put(t,lo,hi,y,over);todo.push_back([this](double)->int{soon={walk(mate_home())};return 1;});}
 bool stopped=false;                                      // something failed in this moment
 void he_goes(){Person& p=*mate;p.leaves=false;shared=-1;const bool holds=p.hands[0].holds||p.hands[1].holds;const Other his(*this);
  if(holds)for(int h=0;h<2;h++)todo.push_back(fingers_to(h,open_hand,.18));
  todo.push_back(now([this]{for(int h=0;h<2;h++)if(hands[h].holds)let_go(h);return 1;}));if(holds)for(int h=0;h<2;h++)todo.push_back(reach(h,[this,h]{return back_off(hands[h].x,h,.12);}));
  todo.push_back([this](double)->int{soon={fingers_to(0,soft_hand,.15),fingers_to(1,soft_hand,.15),walk(mate_home())};return 1;});}
 Body mate_home()const{return mate->home;}                // `home` is not exchanged
 // Waits until he stands and holds.
 Task he_is_ready(Thing t){auto s=std::make_shared<double>(0);return [this,t,s](double dt)->int{if(!mate->todo.empty())return (*s+=dt)>60?fail(far,t):0;if(!he_has(t))return fail(far,t);return 1;};}
 V flat_way(V d)const{d.y=0;const double l=norm(d);return l>1e-6?d/l:V{0,0,1};}
 // Where somebody (the one whose turn it is) stands best to take t from that side.
 bool side(Thing t,V u,Body& b,double& cost){const double n=edge(t.i,pose(t),u);bool ok=false;for(double k:{1.,.7,.4,0.}){if(ok)break;const auto l=beside_it(t.i,pose(t),u,n*k);bulk={{t.i,pose(t)}};ok=stand(l,b,t.i)&&b.lie<.5;bulk.clear();if(ok)ok=both_hold(t,b);}if(!ok)return false;bulk={{t.i,pose(t)}};cost=std::hypot(b.x-body.x,b.z-body.z)+3*crowded(b)+.8*std::abs(b.high-1.3*is.k);bulk.clear();return true;}
 // He alone holds a part that is still on the car, with both hands, while the other sees to its last screws.
 Task he_holds(Thing t){return slowly([this,t](double)->int{
   if(he_has(t)){say(done,t);return 1;}shared=t.i;Body best,mine;double least=1e9;const bool room_=two_sides(t,false,mine,best);      // where he leaves a place for me, who will take the other end
   {const Other his(*this);if(room_)least=0;else for(int k=0;k<8;k++){Body b;double c;if(side(t,{std::sin(k*pi/4),0,std::cos(k*pi/4)},b,c)&&c<least){least=c;best=b;}}
    if(least<1e8)todo={walk(best),take_hold(t,0,true,0)};}
   if(least<1e8)calls(t,2);
   if(least>1e8)return fail(far,t);mate->leaves=false;soon={he_is_ready(t),now([this,t]{say(done,t);return 1;})};return 1;});}
 // Where it will sit on the car, when it can go there from here.
 bool seat_of(int i,Pose& at)const{if(attached(i))return false;const int own=parts[i].twin<0?i:parts[i].twin;const int b=target(own);if(b!=-1)return false;at=frame_at(b,parts[own].group)*parts[own].seat;return true;}
 // Whether two who take it like this can also hold it there: who carries a thing takes it so that it goes where it belongs.
 // How it lies on the floor on its flattest side, and on the other face.
 void turned_over(int i,Pose flat[2])const{const Whole& w=whole(i);const V m=w.middle,e=w.hi-w.lo;flat[0]=comes_to_lie(i,flat[0]);const V along=flat_way(flat[0].turn(e.x>=e.y&&e.x>=e.z?V{1,0,0}:e.y>=e.z?V{0,1,0}:V{0,0,1}));
  const Q q=normalized(rotation(along,pi)*flat[0].q);Pose at{flat[0].at(m)-basis(q)*m,q};at.x.y+=.05;flat[1]=comes_to_lie(i,at);}
 // at: null when it goes nowhere in particular; flat: how it will lie on the floor, null when there is no place.
 bool suits(Thing t,const Pose* at,const Pose* flat,const Body me,const Body him){
  const auto hold=[&](const Body& b){body=b;for(bool wide:{false,true}){Pose x[2];bool all=true;for(int h=0;h<2;h++)all=all&&grasp(h,t,true,x[h],wide)&&norm(wrist(x[h])-shoulder(body,h))<=is.reach+.02;if(!all&&!wide)continue;if(!all)return false;for(int h=0;h<2;h++){hands[h].holds=t;hands[h].rel=inverse(pose(t))*x[h];}return true;}return false;};
  const As_they_are back_(*this);bool ok=hold(me);{const Other his(*this);ok=ok&&hold(him);}
  if(ok&&at){Key k{pose(t),me,him};k=turned_to(t,k,at->at(whole(t.i).middle),turn_about(k.at.q,at->q));k.at=*at;ok=both_stand(t,k);}
  if(ok&&flat){const V m=whole(t.i).middle;bool any=false;
   for(int half_=0;half_<4&&!any;half_++){const Pose& f=flat[half_>>1];const Q q=half_&1?normalized(rotation({0,1,0},pi)*f.q):f.q;const V to=f.at(m);Key k{pose(t),me,him};k=turned_to(t,k,to,turn_about(k.at.q,q));k.at={to-basis(q)*m,q};any=both_stand(t,k);}ok=any;}
  return ok;}
 std::shared_ptr<Pose> aim;                               // right below them, where they are about to lay it
 // From which sides both get at it, the ends first; had: he holds it already and stays.
 // over: they want to lay it on its other side.
 bool two_sides(Thing t,bool had,Body& me,Body& him,bool over=false){const Whole& w=whole(t.i);const Pose at=pose(t);V a=at.turn(w.hi.x-w.lo.x>w.hi.z-w.lo.z?V{1,0,0}:V{0,0,1});a=flat_way(a);
   double least=1e9;const V m=at.at(w.middle);const V from=had?flat_way(V{mate->body.x,0,mate->body.z}-V{m.x,0,m.z}):V{};const auto turned=[&](V u,double r){return u*std::cos(r)+V{u.z,0,-u.x}*std::sin(r);};
   Pose goal,flat[2];bool there=seat_of(t.i,goal);if(aim){goal=*aim;there=true;}if(attached(t.i)){const Way off_=way_out(t.i);if(is_out(off_,t.i)){goal={at.x+off_.end(),at.q};there=true;}}      // who takes it off the car stands so that he can lift it out
   const bool down=(attached(t.i)||over)&&[&]{for(const auto& y:yard)if(y[4]<.1&&spot(t.i,{y[0],0,y[1]},{y[2],0,y[3]},y[4],flat[0])){turned_over(t.i,flat);if(over){const Pose f=flat[face_up(t.i,flat[0].q)==parts[t.i].face];flat[0]=flat[1]=f;}return true;}return false;}();      // what comes off the car is laid down next
   for(int k=0;k<8;k++){const double r=(k<2?k*pi:k<4?(k-1.5)*pi:(2*(k-4)+1)*pi/4);const V u=turned(a,r);const bool along=k<2;if(had&&dot(u,from)>-.5)continue;if(k>3&&least<40)break;
    Body b,c;double x,y=0;if(!side(t,u,b,x)||x+(along?0:.8)>=least)continue;if(!had){const Other his(*this);bool ok=false;for(double o:{0.,pi/4,-pi/4})if(!ok)ok=side(t,turned(u*-1.,o),c,y)&&std::hypot(b.x-c.x,b.z-c.z)>.55;if(!ok)continue;}else if(std::hypot(b.x-mate->body.x,b.z-mate->body.z)<.55)continue;
    double v=x+y+(along?0:.8);if(v>=least)continue;if(there&&!suits(t,&goal,nullptr,b,had?mate->body:c))v+=50;if(down&&!suits(t,nullptr,flat,b,had?mate->body:c))v+=over?50:25;if(v<least){least=v;me=b;if(!had)him=c;}}
   return least<(over||aim?50:1e8);}
 // Both take it, from opposite sides.
 Task we_take(Thing t,bool over=false){return slowly([this,t,over](double)->int{
   if(both_have(t))return 1;if(whole(t.i).mass>lifts())return fail(heavy,t,whole(t.i).mass);shared=t.i;Body me,him;bool had=he_has(t);
   if(!two_sides(t,had,me,him,over)){if(!had||attached(t.i)||!i_have(t))return fail(far,t);had=false;if(!two_sides(t,false,me,him,over))return fail(far,t);}      // from where he stands there is no place left for me: he takes it from another side
   mate->leaves=false;
   if(!had&&!aim)calls(t,over?4:whole(t.i).mass*9.81>is.heft?1:attached(t.i)?2:3);
   if(!had){const bool holds=he_has(t);const Other his(*this);todo.clear();if(holds){for(int h=0;h<2;h++)todo.push_back(fingers_to(h,open_hand,.16));todo.push_back(now([this,t]{for(int h=0;h<2;h++)hands[h].holds={};if(!gripped(t))released(t.i);return 1;}));for(int h=0;h<2;h++)todo.push_back(reach(h,[this,h]{return back_off(hands[h].x,h,.12);}));}
    todo.push_back(walk(him));todo.push_back(take_hold(t,0,true,0));}
   soon={walk(me),take_hold(t,0,true,0),he_is_ready(t)};return 1;});}
 bool settled_=false;                                       // both stand and hold as it suits the two of them; who is on his way out still has his hands on it
 bool may_fail=false;                                     // whether the other one gets there is not certain, and it does not stop me
 // I hold it, and he comes to the other side. Then I take hold of my end anew, as it suits the two of us. When he finds no way, nothing has changed.
 Task he_joins(Thing t,Pose to,bool only=false){return slowly([this,t,to,only](double)->int{Body b,c;bool ok;aim=std::make_shared<Pose>(to);settled_=false;{const Other his(*this);ok=two_sides(t,true,b,c);if(ok){todo.clear();todo.push_back(walk(b));todo.push_back(take_hold(t,0,true,0));}}if(!ok){aim=nullptr;return only?fail(far,t):1;}
  calls(t,3);may_fail=true;mate->leaves=false;auto s=std::make_shared<double>(0);
  soon={slowly([this,t,s](double dt)->int{if(!mate->todo.empty()&&(*s+=dt)<40)return 0;may_fail=false;Body x,y;if(!mate->todo.empty()||!he_has(t)||!two_sides(t,true,x,y)){mate->todo.clear();he_goes();aim=nullptr;return 1;}      // I let go only when there is a place for me at the other end
   shared=t.i;soon={fingers_to(0,open_hand,.16),fingers_to(1,open_hand,.16),now([this]{for(int h=0;h<2;h++)hands[h].holds={};return 1;}),reach(0,[this]{return back_off(hands[0].x,0,.12);}),reach(1,[this]{return back_off(hands[1].x,1,.12);}),we_take(t),now([this]{aim=nullptr;settled_=true;return 1;})};return 1;})};return 1;});}
 // Straight down with it to there.
 Task we_lower(Thing t,Pose to){return slowly([this,t,to](double)->int{Key k=here(t);k.at=to;if(!both_stand(t,k))return fail(far,t);soon={we_move(t,{k},1.4)};for(auto& f:we_let_go(t))soon.push_back(f);return 1;});}
 // How the one whose turn it is stands with what he holds there: upright if that will do, on the side where he is.
 bool goes_with(Thing t,const Pose& at,V u,Body& best){const auto [ok,b]=once(4,2,[&]{Body b=best;const bool ok=goes_with_(t,at,u,b);return std::pair<bool,Body>(ok,b);});best=b;return ok;}
 bool goes_with_(Thing t,const Pose& at,V u,Body& best){const auto l=wrists_at(t,at);if(l.empty())return false;V m{};for(const auto& r:l)m+=r.p*(1./l.size());const auto& ground_=floor_map(.12,true,false);double least=1e9;
  for(double high:{1.42,1.32,1.2,1.1,.92,.74,.60,.48})for(double lean:{.05,.22,.42})for(double turn_:{0.,.4,-.4}){Body b=best;b.lie=0;b.high=high*is.k;b.lean=lean;b.yaw=std::atan2(-u.x,-u.z)+turn_;if(b.high>upright(lean)+.01)continue;const V f=ahead(b);
   for(double off:{.18,.26,.34,.42,.5}){b.x=m.x-f.x*(off+lean);b.z=m.z-f.z*(off+lean);const double s=strain(b,l);if(s>is.reach-.02||ground_[cell(b.x,b.z)]==2)continue;const double v=1.4*(1.42-high)+lean+.3*std::abs(turn_)+2*std::max(0.,s-.5)+.6*std::hypot(b.x-best.x,b.z-best.z);if(v>=least)continue;const double in=in_himself(t.i,at,b);if(v+12*std::max(0.,in)<least&&in<.08){least=v+12*std::max(0.,in);best.high=b.high;}else continue;keep_=b;}}
  if(least<1e8){best=keep_;return true;}Body b=best;const bool ok=stand(l,b,t.i)&&b.lie<.5;if(!ok)return false;best=b;return true;}      // nobody carries lying down
 Body keep_;
 // ---- the way of what both hold
 struct Key {Pose at;Body me,him;};
 Key here(Thing t)const{return {pose(t),body,mate->body};}
 // The same three, moved and turned together over the floor so that the middle of the thing comes to p.
 Key turned_to(Thing t,const Key& k,V p,double turn_)const{const Q q=rotation({0,1,0},turn_);const V m=k.at.at(whole(t.i).middle),d=V{p.x,m.y,p.z};Key n=k;n.at.q=normalized(q*k.at.q);n.at.x=d+basis(q)*(k.at.x-m);
  for(Body* b:{&n.me,&n.him}){const V r=basis(q)*(V{b->x,0,b->z}-V{m.x,0,m.z});b->x=p.x+r.x;b->z=p.z+r.z;b->yaw+=turn_;}return n;}
 // Both find their stance for this pose of it. False when one of them cannot.
 bool both_stand(Thing t,Key& k){const V m=k.at.at(whole(t.i).middle);const V a=flat_way(V{k.me.x,0,k.me.z}-V{m.x,0,m.z}),b=flat_way(V{k.him.x,0,k.him.z}-V{m.x,0,m.z});if(!goes_with(t,k.at,a,k.me))return false;const Other his(*this);return goes_with(t,k.at,b,k.him);}
 Task we_move(Thing t,std::vector<Key> l,double slow=1){struct S {std::vector<Key> l;std::vector<double> T;double t=0,all=0;};auto s=std::make_shared<S>();s->l=std::move(l);
  return [this,t,s,slow](double dt)->int{
   if(!both_have(t))return fail(empty,t);
   if(s->T.empty()){s->l.insert(s->l.begin(),here(t));const V m=whole(t.i).middle;for(std::size_t k=1;k<s->l.size();k++){const Key &a=s->l[k-1],&b=s->l[k];double T=std::max(norm(b.at.at(m)-a.at.at(m))/.75,turn_between(a.at.q,b.at.q)/.9);
      for(auto [x,y]:{std::pair{&a.me,&b.me},std::pair{&a.him,&b.him}})T=std::max({T,std::hypot(x->x-y->x,x->z-y->z)/.8,std::abs(x->high-y->high)/.35,std::abs(x->lean-y->lean)/.5,std::abs(std::remainder(x->yaw-y->yaw,2*pi))/1.2});s->T.push_back(T*slow+1e-6);s->all+=s->T.back();}s->all*=1.3;}
   s->t+=dt;const double u=std::min(1.,s->t/s->all),e=std::min(.35,.5/s->all),g=u<e?u*u/(2*e*(1-e)):u>1-e?1-(1-u)*(1-u)/(2*e*(1-e)):(u-.5*e)/(1-e);      // it starts and stops softly
   double at=g*s->all/1.3;std::size_t k=0;while(k+1<s->T.size()&&at>s->T[k])at-=s->T[k++];const double v=std::clamp(at/s->T[k],0.,1.);const Key &a=s->l[k],&b=s->l[k+1];
   const auto go=[&](Body& x,const Body& p,const Body& q){const double was_x=x.x,was_z=x.z;x.x=p.x+(q.x-p.x)*v;x.z=p.z+(q.z-p.z)*v;x.yaw=p.yaw+std::remainder(q.yaw-p.yaw,2*pi)*v;x.high=p.high+(q.high-p.high)*v;x.lean=p.lean+(q.lean-p.lean)*v;x.step+=std::hypot(x.x-was_x,x.z-was_z);};
   go(body,a.me,b.me);go(mate->body,a.him,b.him);const V m=whole(t.i).middle;const Q q=part_way(a.at.q,b.at.q,v);const V c=a.at.at(m)+(b.at.at(m)-a.at.at(m))*v;put_at(t,{c-basis(q)*m,q});hold_on();{const Other his(*this);hold_on();}
   return u>=1;};}
 // As it sits on the car, only turned about the upright: so it is carried. What lies on its side stays as it is.
 Q level(int i,Q q)const{const Q s=parts[parts[i].twin<0?i:parts[i].twin].seat.q,r=normalized(q*Q{s.w,-s.x,-s.y,-s.z});const Q l=normalized(rotation({0,1,0},2*std::atan2(r.y,r.w))*s);return turn_between(l,q)<.9?l:q;}
 // At a height where the arms hang down with it.
 bool lifted(Thing t,Key& k,double more=0){const V m=whole(t.i).middle,c=k.at.at(m);k.at.q=level(t.i,k.at.q);double y=0;int n=0;for(const auto& r:wrists_at(t,k.at)){y+=r.p.y;n++;}{const Other his(*this);for(const auto& r:wrists_at(t,k.at)){y+=r.p.y;n++;}}
  const double w=.95*std::min(is.k,mate->is.k)+more;k.at.x.y+=w-y/std::max(1,n);(void)c;return both_stand(t,k);}
 // From k over the floor to where the middle is at p and it is turned by `turn_`: the corners of the way. False when there is none.
 bool we_go(Thing t,const Key& k,V p,double turn_,double near,std::vector<Key>& out){const auto [ok,l]=once(5,8,[&]{std::vector<Key> l=out;const bool ok=we_go_(t,k,p,turn_,near,l);return std::pair<bool,std::vector<Key>>(ok,l);});out=l;return ok;}
 bool we_go_(Thing t,const Key& k,V p,double turn_,double near,std::vector<Key>& out){const Whole& w=whole(t.i);const V m=k.at.at(w.middle);const V h=half(w,k.at.q);
  V a=k.at.turn(w.hi.x-w.lo.x>w.hi.z-w.lo.z?V{1,0,0}:V{0,0,1});const V e=w.hi-w.lo;double al=.5*std::max(e.x,e.z),ac=.5*std::min(e.x,e.z);if(std::abs(a.y)>.7){a={0,0,1};al=h.z;ac=h.x;}a=flat_way(a);const double yaw=std::atan2(a.x,a.z);const V c{a.z,0,-a.x};
  const auto feet=draw_floor(.12,true,true,t.i);const auto air=air_map(m.y-h.y,m.y+h.y,t.i);pair_::Floor f{feet,air,al,ac,{}};int n=0;for(const Body* b:{&k.me,&k.him}){const V r=V{b->x,0,b->z}-V{m.x,0,m.z};f.stand[n][0]=dot(r,a);f.stand[n][1]=dot(r,c);n++;}
  pair_::Place from{m.x,m.z,yaw},s=from,to{p.x,p.z,yaw+turn_};if(!f.settle(s,2.6)||!f.settle(to,near))return false;const auto l=f.way(s,to);if(l.empty())return false;
  if(std::hypot(s.x-from.x,s.z-from.z)>.01||std::abs(s.yaw-from.yaw)>.01)out.push_back(turned_to(t,k,{s.x,0,s.z},s.yaw-from.yaw));for(const auto& q:l){const Key& b=out.empty()?k:out.back();const V now_=b.at.at(w.middle);(void)now_;out.push_back(turned_to(t,k,{q.x,0,q.z},std::remainder(q.yaw-yaw,2*pi)));}return true;}
 static double yaw_of(Q q){return 2*std::atan2(q.y,q.w);}
 double turn_about(Q a,Q b)const{const Q r=normalized(b*Q{a.w,-a.x,-a.y,-a.z});return std::remainder(yaw_of(r),2*pi);}
 // Off the car: along its free way, both with it.
 Task we_pull(int i,Way w,Pose at){return slowly([this,i,w,at](double)->int{const Thing t{part,i};std::vector<Key> l;Key k=here(t);
   for(int n=w.after>0?0:1;n<2;n++){k.at={n?at.x+w.end():at.x+w.dir*w.free,at.q};if(!both_stand(t,k))return fail(far,t);l.push_back(k);}
   come_off(i,carried);soon={we_move(t,l,1.4),now([this,t]{say(done,t);return 1;})};return 1;});}
 // From where they hold it to the place on the car, back the way that it came off.
 Task we_fit(int i,int own,int b,Way w,Pose at){return slowly([this,i,own,b,w,at](double)->int{const Thing t{part,i};const Pose before{at.x+w.end(),at.q},mid{at.x+w.dir*w.free,at.q};const V m=whole(i).middle;
   Key k=here(t);std::vector<Key> l;if(!lifted(t,k))return fail(far,t);l.push_back(k);const double turn_=turn_about(k.at.q,at.q);bool gone=we_go(t,k,before.at(m),turn_,2.6,l);for(double more:{.3,.55})if(!gone){Key u=here(t);if(!lifted(t,u,more))break;l={u};gone=we_go(t,u,before.at(m),turn_,2.6,l);}if(!gone)return fail(blocked,{});
   Key up=l.back();up.at.q=at.q;up.at.x+=V{0,std::max(0.,before.at(m).y-up.at.at(m).y),0};if(!both_stand(t,up))return fail(far,t);l.push_back(up);
   for(const Pose& p:w.after>0?std::vector<Pose>{before,mid,at}:std::vector<Pose>{before,at}){const V d=p.at(m)-up.at.at(m);up.me.x+=d.x;up.me.z+=d.z;up.him.x+=d.x;up.him.z+=d.z;up.at=p;if(!both_stand(t,up))return fail(far,t);l.push_back(up);}
   mate->leaves=true;soon={we_move(t,l,1.2),now([this,own,i,b]{const Thing t{part,own};if(own!=i)exchange(own,i);settle_on(own,b);hold_on();say(done,t);return 1;})};
   for(int h=0;h<2;h++)soon.push_back(fingers_to(h,open_hand,.16));soon.push_back(now([this]{for(int h=0;h<2;h++)hands[h].holds={};return 1;}));for(int h=0;h<2;h++){soon.push_back(reach(h,[this,h]{return back_off(hands[h].x,h,.12);}));soon.push_back(fingers_to(h,soft_hand,.12));}return 1;});}
 // It lies, and all four hands leave it.
 std::vector<Task> we_let_go(Thing t){std::vector<Task> l{now([this]{mate->leaves=false;const Other his(*this);for(int h=0;h<2;h++)todo.push_back(fingers_to(h,open_hand,.16));return 1;}),fingers_to(0,open_hand,.16),fingers_to(1,open_hand,.16),
   now([this,t]{for(int h=0;h<2;h++)hands[h].holds={};auto& p=parts[t.i];mate->hands[0].holds=mate->hands[1].holds={};p.face=face_up(t.i,p.at.q);p.where=lying;p.falls=true;p.quiet=0;p.v=p.w={};he_goes();say(done,t);return 1;})};
  for(int h=0;h<2;h++){l.push_back(reach(h,[this,h]{Pose p=back_off(hands[h].x,h,.12);p.x.y+=.05;return p;}));l.push_back(fingers_to(h,soft_hand,.12));}return l;}
 // Down to a free place there, until it lies.
 Task we_put(Thing t,V lo,V hi,double y,bool over=false){return slowly([this,t,lo,hi,y,over](double)->int{const V mid=(lo+hi)*.5,m=whole(t.i).middle;bool room_=false;
   for(double more:{0.,.3,.55}){Key k=here(t);if(!lifted(t,k,more)){if(more==0)return fail(far,t);break;}      // no way at the height of their hips: over what lies there
   for(int n=0;n<5;n++){V a=lo,z=hi;if(n){(n&1?z:a).x=mid.x;(n<3?z:a).z=mid.z;}Pose to;if(!spot(t.i,a,z,y,to))continue;room_=true;to=comes_to_lie(t.i,to);
    const V e=whole(t.i).hi-whole(t.i).lo;V along=to.turn(e.x>=e.y&&e.x>=e.z?V{1,0,0}:e.y>=e.z?V{0,1,0}:V{0,0,1});along=flat_way(along);
    for(int half_=0;half_<4;half_++){Q q=to.q;if(half_&2)q=normalized(rotation(along,pi)*q);if(half_&1)q=normalized(rotation({0,1,0},pi)*q);      // either end first, and either face down: not on their fingers
     Pose at{to.at(m)-basis(q)*m,q};if(half_&2){at.x.y+=.05;at=comes_to_lie(t.i,at);}if(over&&face_up(t.i,at.q)==parts[t.i].face)continue;std::vector<Key> l{k};if(!we_go(t,k,at.at(m),turn_about(k.at.q,at.q),.8,l))continue;
     Key end=l.back();const V d=at.at(m)-end.at.at(m);end.me.x+=d.x;end.me.z+=d.z;end.him.x+=d.x;end.him.z+=d.z;end.at=at;if(!both_stand(t,end))continue;if(n<4||half_<3){const Laid laid(*this,t,at);Body x,z_;if(!two_sides(t,false,x,z_))continue;}      // somewhere where they can take it up again
     l.push_back(end);
     soon={we_move(t,l,1.)};for(auto& f:we_let_go(t))soon.push_back(f);return 1;}}
   }
   return room_?fail(far,t):fail(full,{});});}
 // Up from the floor.
 Task we_lift(Thing t){return slowly([this,t](double)->int{Key k=here(t);if(!lifted(t,k))return fail(far,t);soon={we_move(t,{k},1.3),now([this,t]{say(done,t);return 1;})};return 1;});}
