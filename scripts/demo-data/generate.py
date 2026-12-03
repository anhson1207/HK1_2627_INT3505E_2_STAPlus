import json, random, collections, datetime as dt
from pathlib import Path
R=random.Random(3505); root=Path(__file__).resolve().parent
anchor=dt.datetime(2026,11,29,14,0,tzinfo=dt.timezone(dt.timedelta(hours=7)))
def iso(t): return t.isoformat(timespec='seconds')
def past(d): return anchor-dt.timedelta(days=d)
def key(p,i): return f'{p}-{i:03d}'
def pick(a): return R.choice(a)
def between(a,b): return a+(b-a)*R.random()
S=['Trần Minh Đức','Nguyễn Hoàng Nam','Lê Thu Trang','Phạm Quang Huy','Đỗ Phương Anh','Vũ Minh Tuấn','Bùi Ngọc Mai','Hoàng Đức Anh','Đặng Khánh Linh','Nguyễn Thành Long']
P=['Nguyễn Hà My','Trần Quốc Bảo','Lê Thảo Nguyên','Phạm Minh Khôi','Đỗ Ngọc Hân','Vũ Anh Tú','Bùi Thanh Hương','Hoàng Gia Huy','Đặng Minh Châu','Nguyễn Hải Đăng']
users=[dict(ref='ADMIN-001',fullName='Nguyễn Anh Sơn',email='admin@crm.example',role='ADMIN',status='ACTIVE',passwordEnv='DEMO_ADMIN_PASSWORD',organizationRef='ORG-001')]
for role,names in [('SALES',S),('SUPPORT',P)]:
 for i,n in enumerate(names,1): users.append(dict(ref=key(role,i),fullName=n,email=f'{role.lower()}{i:02}@crm.example',role=role,status='ACTIVE',passwordEnv=f'DEMO_{role}_PASSWORD',organizationRef='ORG-001'))
U={x['ref']:x for x in users}; sales=[x['ref'] for x in users if x['role']=='SALES']; support=[x['ref'] for x in users if x['role']=='SUPPORT']
last=['Nguyễn','Trần','Lê','Phạm','Hoàng','Vũ','Đặng','Bùi','Đỗ','Ngô','Dương','Đinh','Lý','Hồ','Phan','Mai','Cao','Tạ','Trịnh','Hà']
mid=['Minh','Hoàng','Thu','Quang','Ngọc','Thanh','Hải','Khánh','Thảo','Gia','Hồng','Anh','Đức','Phương','Tuấn','Bảo','Hữu','Kim']
first=['An','Bình','Chi','Dũng','Giang','Hà','Hải','Hạnh','Hiếu','Hòa','Huy','Khang','Lan','Linh','Mai','Nam','Nga','Nhi','Phong','Quân','Sang','Thảo','Trang','Trung','Tú','Việt','Yến','Vân','Vy','Nhung']
names=R.sample([f'{a} {b} {c}' for a in last for b in mid for c in first],200)
sectors=['Giáo dục','Bán lẻ','Logistics','Nội thất','Dịch vụ IT','Sản xuất','Kế toán','Du lịch','Thực phẩm','Y tế','Xây dựng','Thương mại']
brands=['An Phúc','Bình Minh','Hải Đăng','Tân Việt','Minh Khang','Hòa Phát Minh','Lam Sơn','Thiên An','Đông Dương','Sao Mai','Hồng Hà','Vạn Lộc','Phú Gia','Thanh Vân','Đại An','Nam Phong','Tân Thành','Lạc Việt','Bắc Hà','Hưng Thịnh','Kim Long','Việt Tín','Ánh Dương','Mộc Lan','An Nhiên']
companies=R.sample([(a,b) for a in brands for b in sectors],200)
products=[('Máy tính văn phòng',12500000,'máy tính'),('Laptop doanh nghiệp',17900000,'laptop'),('Máy in đa năng',5200000,'máy in'),('Bộ thiết bị mạng',7800000,'thiết bị mạng'),('Màn hình 24 inch',3100000,'màn hình'),('Máy quét tài liệu',4600000,'máy quét'),('Gói bảo trì IT 12 tháng',18000000,'gói bảo trì'),('Thiết bị hội nghị trực tuyến',9500000,'thiết bị hội nghị'),('Bộ lưu điện UPS',3600000,'UPS'),('Bộ thiết bị văn phòng',21000000,'thiết bị văn phòng')]
regions=['Hà Nội','Hải Phòng','Đà Nẵng','TP. Hồ Chí Minh','Bắc Ninh','Quảng Ninh','Cần Thơ','Bình Dương','Hưng Yên','Nghệ An']
source=['WEBSITE']*45+['FACEBOOK']*30+['ZALO']*30+['GOOGLE_ADS']*25+['REFERRAL']*20+['SOCIAL_MEDIA']*12+['EMAIL']*10+['PHONE']*10+['EVENT']*12+['OTHER']*6; R.shuffle(source)
statuses=['CONVERTED']*100+['NEW']*30+['CONTACTED']*30+['QUALIFIED']*25+['LOST']*15
leads=[]; customers=[]; activities=[]; deals=[]; tickets=[]; followups=[]; notifications=[]; conversations=[]; messages=[]
for i,st in enumerate(statuses,1):
 p,price,short=pick(products); company,sector=companies[i-1]; region=pick(regions); qty=R.randint(2,18); owner=sales[(i-1)%10]; created=past(R.randint(35,179) if st=='CONVERTED' else R.randint(0 if st=='NEW' else 4,179)); created=created.replace(hour=R.randint(8,16),minute=R.randint(0,59))
 if created>anchor: created=anchor-dt.timedelta(hours=1)
 update=between(created,min(anchor,created+dt.timedelta(days=12))) if st!='NEW' else created
 budget=price*qty; reason=pick(['chưa duyệt ngân sách','đã chọn nhà cung cấp khác','hoãn kế hoạch mua sắm','không phản hồi sau nhiều lần liên hệ'])
 notes=f'{company} cần {qty} {short} cho bộ phận tại {region}. Ngân sách dự kiến {budget:,} VND. '+{'NEW':'Chưa liên hệ, cần xác minh nhu cầu.','CONTACTED':'Đã trao đổi lần đầu, đang chờ danh sách yêu cầu.','QUALIFIED':'Đã xác nhận nhu cầu và người phụ trách mua hàng.','LOST':f'Dừng theo dõi vì {reason}.','CONVERTED':'Đã xác minh thông tin và chuyển thành hồ sơ khách hàng.'}[st]
 l=dict(ref=key('LEAD',i),organizationRef='ORG-001',fullName=names[i-1],email=f'lead{i:03}@customer.example',phone=f'090000{i:04}',company=f'Công ty {sector} {company}',region=region,industry=sector,source=source[i-1],status=st,assignedUserRef=owner,notes=notes,product=p,quantity=qty,estimatedBudgetVnd=budget,createdAt=iso(created),updatedAt=iso(update)); leads.append(l)
 if st=='CONVERTED':
  c=dict(ref=key('CUS',i),leadRef=l['ref'],organizationRef='ORG-001',fullName=l['fullName'],email=l['email'],phone=l['phone'],company=l['company'],status='ACTIVE',assignedUserRef=owner,notes=f'Chuyển từ {l["ref"]}; quan tâm {p}, khu vực {region}.',createdAt=iso(update),updatedAt=iso(update)); customers.append(c)
  for j,(typ,content) in enumerate([('CALL',f'Xác nhận số lượng {qty} {short}, nhu cầu sử dụng và ngân sách.'),('EMAIL',f'Gửi thông tin sản phẩm {p}, thông số và chính sách bảo hành.'),('NOTE',f'Xác nhận thông tin liên hệ của {l["fullName"]}; tạo hồ sơ khách hàng.')]):
   activities.append(dict(ref=key('ACT',len(activities)+1),leadRef=l['ref'],customerRef=c['ref'],authorRef=owner,type=typ,content=content,occurredAt=iso(created+(update-created)*(j+1)/3)))
# Mix stages across sales; do not bias a particular month or sales owner
stages=['WON']*40+['LOST']*10+['NEGOTIATION']*10+['PROPOSAL']*10+['OPEN']*10; R.shuffle(stages)
for i,stage in enumerate(stages,1):
 c=customers[i-1]; l=leads[i-1]; created=dt.datetime.fromisoformat(c['createdAt'])+dt.timedelta(hours=1); upd=between(created,min(anchor-dt.timedelta(days=2),created+dt.timedelta(days=22))); amount=l['estimatedBudgetVnd']*R.choice([95,97,100,105,110])//100
 d=dict(ref=key('DEAL',i),organizationRef='ORG-001',customerRef=c['ref'],leadRef=l['ref'],salesRef=c['assignedUserRef'],dealName=f'{l["product"]} – {c["company"]}',amount=amount,currency='VND',stage=stage,notes={'WON':'Đã xác nhận đơn hàng và bàn giao chăm sóc sau bán.','LOST':'Khách hàng không tiếp tục phương án báo giá.','NEGOTIATION':'Đang thống nhất chiết khấu và điều khoản thanh toán.','PROPOSAL':'Đã gửi báo giá, chờ phản hồi.','OPEN':'Đang khảo sát yêu cầu chi tiết.'}[stage],createdAt=iso(created),updatedAt=iso(upd),closedAt=iso(upd) if stage in ['WON','LOST'] else None,expectedCloseAt=iso(upd if stage in ['WON','LOST'] else anchor+dt.timedelta(days=R.randint(2,35)))); deals.append(d)
won=[d for d in deals if d['stage']=='WON']; ticket_states=['OPEN']*25+['IN_PROGRESS']*25+['RESOLVED']*30+['CLOSED']*20; R.shuffle(ticket_states)
issues=[('Hướng dẫn cài đặt ban đầu','Khách cần hướng dẫn thiết lập và sử dụng lần đầu.'),('Kiểm tra kết nối thiết bị','Khách báo kết nối không ổn định khi sử dụng.'),('Xác nhận bảo hành','Khách cần xác minh thời hạn và điều kiện bảo hành.'),('Bổ sung tài liệu hướng dẫn','Khách đề nghị gửi tài liệu sử dụng cho nhân viên mới.'),('Kiểm tra bàn giao','Cần xác nhận danh sách thiết bị và biên bản bàn giao.'),('Hỗ trợ cấu hình','Khách cần điều chỉnh cấu hình theo môi trường làm việc.'),('Đối soát hóa đơn','Khách yêu cầu kiểm tra thông tin trên chứng từ.'),('Đặt lịch kiểm tra định kỳ','Khách muốn bố trí lịch kiểm tra sau bàn giao.'),('Xử lý lỗi vận hành','Khách phản ánh thiết bị hoặc dịch vụ hoạt động bất thường.'),('Hướng dẫn bảo trì','Khách hỏi quy trình vệ sinh và bảo trì định kỳ.')]
prior=['LOW']*30+['MEDIUM']*50+['HIGH']*20; R.shuffle(prior)
for i,(st,priority) in enumerate(zip(ticket_states,prior),1):
 d=won[(i-1)%40]; c=customers[int(d['customerRef'].split('-')[1])-1]; issue,desc=issues[((i-1)//40+(i-1)%40)%len(issues)]; start=dt.datetime.fromisoformat(d['closedAt'])+dt.timedelta(hours=1); created=between(start,anchor-dt.timedelta(hours=2)); resolved=st in ['RESOLVED','CLOSED']; due=created+dt.timedelta(hours={'HIGH':8,'MEDIUM':24,'LOW':72}[priority]); updated=between(created,min(anchor,created+dt.timedelta(hours=96))) if st!='OPEN' else created
 tickets.append(dict(ref=key('TICKET',i),organizationRef='ORG-001',customerRef=c['ref'],dealRef=d['ref'],salesRef=d['salesRef'],supportRef=support[(i-1)%10],subject=f'{issue} – {c["company"]}',description=f'{desc} Liên quan đơn {d["dealName"]}. Người liên hệ: {c["fullName"]}.',priority=priority,status=st,createdAt=iso(created),updatedAt=iso(updated),slaDueAt=iso(due),resolvedAt=iso(updated) if resolved else None,csat=R.choices([3,4,5],[10,35,55])[0] if st=='CLOSED' else None,resolutionNote=pick(['Đã hướng dẫn từ xa, khách xác nhận sử dụng bình thường.','Đã gửi tài liệu và xác nhận lại với khách hàng.','Đã phối hợp bộ phận phụ trách, khách xác nhận yêu cầu được xử lý.']) if resolved else None))
# 20 follow-ups for each target type; 20 per semantic timing category
for i in range(1,61):
 typ=['LEAD','CUSTOMER','DEAL'][(i-1)//20]; pool={'LEAD':[l for l in leads if l['status'] in ['CONTACTED','QUALIFIED']],'CUSTOMER':customers,'DEAL':[d for d in deals if d['stage'] not in ['WON','LOST']]}[typ]; target=pool[(i-1)%len(pool)]; state=['OVERDUE','UPCOMING','COMPLETED'][(i-1)%3]; due=anchor+dt.timedelta(days=R.randint(1,14) if state=='UPCOMING' else -R.randint(1,10)); tc=dt.datetime.fromisoformat(target['createdAt']); due=max(due,tc+dt.timedelta(hours=2)); created=min(anchor,due-dt.timedelta(hours=1)); created=max(tc,created-dt.timedelta(days=3)); name=target.get('fullName',target.get('dealName')); task=pick({'LEAD':['Gọi xác nhận nhu cầu','Gửi thông tin sản phẩm','Hẹn tư vấn lại'],'CUSTOMER':['Hỏi tình hình sử dụng','Xác nhận nhu cầu mua bổ sung','Gửi lịch kiểm tra định kỳ'],'DEAL':['Nhắc phản hồi báo giá','Trao đổi điều khoản thanh toán','Hẹn chốt phương án'] }[typ]);
 followups.append(dict(ref=key('FOLLOW',i),organizationRef='ORG-001',targetType=typ,targetRef=target['ref'],assignedUserRef=target.get('assignedUserRef',target.get('salesRef')),title=f'{task} – {name}',description=f'{task}; cập nhật kết quả vào hồ sơ {target["ref"]}.',status='COMPLETED' if state=='COMPLETED' else 'PENDING',demoTiming=state,dueAt=iso(due),createdAt=iso(created),completedAt=iso(min(anchor,due+dt.timedelta(hours=1))) if state=='COMPLETED' else None))
# notifications: real entities, 60 read / 40 unread
for i in range(1,101):
 typ=['LEAD_ASSIGNED','DEAL_WON','TICKET_ASSIGNED','FOLLOW_UP','TICKET_UPDATED'][(i-1)%5]; pool={'LEAD_ASSIGNED':leads,'DEAL_WON':won,'TICKET_ASSIGNED':tickets,'FOLLOW_UP':followups,'TICKET_UPDATED':tickets}[typ]; obj=pool[((i-1)//5*7+(i-1)%5)%len(pool)]; receiver=obj.get('supportRef') if typ.startswith('TICKET') else obj.get('assignedUserRef',obj.get('salesRef')); title={'LEAD_ASSIGNED':'Lead được phân công','DEAL_WON':'Cơ hội đã chốt','TICKET_ASSIGNED':'Ticket cần tiếp nhận','FOLLOW_UP':'Nhắc lịch chăm sóc','TICKET_UPDATED':'Cập nhật Ticket'}[typ]; when=obj.get('updatedAt',obj['createdAt']) if typ in ['DEAL_WON','TICKET_UPDATED'] else obj['createdAt']; label=obj.get('fullName',obj.get('dealName',obj.get('subject',obj.get('title')))); notifications.append(dict(ref=key('NOTIF',i),organizationRef='ORG-001',userRef=receiver,type=typ,title=title,message=f'{title}: {label}.',targetRef=obj['ref'],read=i<=60,createdAt=when,readAt=iso(between(dt.datetime.fromisoformat(when),anchor)) if i<=60 else None))
# 30 unique direct pairs, including cross-role pairs and admin
pairs=[(sales[i],support[i]) for i in range(10)]+[(sales[i],sales[(i+1)%10]) for i in range(5)]+[(support[i],support[(i+1)%10]) for i in range(5)]+[('ADMIN-001',sales[i]) for i in range(5)]+[('ADMIN-001',support[i]) for i in range(5)]
groups=[('Kinh doanh STAPlus',['ADMIN-001']+sales),('Hỗ trợ khách hàng',['ADMIN-001']+support),('Bàn giao sau bán',sales[:5]+support[:5]),('Theo dõi khách hàng doanh nghiệp',sales[5:]+support[5:]),('Điều phối công việc',['ADMIN-001']+sales[::2]+support[::2])]
# scripts use context appropriate to roles. 7 pairs of dialogue and optional closing, with varying phrasing.
for i,(kind,name,members) in enumerate([('DIRECT',None,list(p)) for p in pairs]+[('GROUP',n,m) for n,m in groups],1):
 ref=key('CHAT',i); sa=[m for m in members if m in sales]; su=[m for m in members if m in support]; topic='handoff' if sa and su else ('sales' if sa else 'support'); actor1=sa[0] if sa else su[0]; actor2=next(m for m in members if m!=actor1); 
 if topic=='handoff':
  pool=[t for t in tickets if t['salesRef'] in sa and t['supportRef'] in su]; pool=pool or [t for t in tickets if t['salesRef'] in sa or t['supportRef'] in su]; t=pick(pool or tickets); c=customers[int(t['customerRef'].split('-')[1])-1]; label=c['company']; subj=t['subject'].split(' – ')[0]; case=t['ref']; 
  script=[f'Cho mình trao đổi nhanh về khách {label} nhé.',f'Ừ, bên mình đang theo dõi yêu cầu {case}.',f'Nội dung khách cần hỗ trợ là {subj.lower()}, mình đã lưu thông tin liên hệ.','Bạn cho mình biết đầu mối phía khách để tiện phối hợp nhé.',f'Đầu mối là {c["fullName"]}, thông tin có trong hồ sơ khách hàng.','Mình sẽ kiểm tra lịch sử trao đổi trước khi liên hệ.','Nhớ đối chiếu thông tin bàn giao và chính sách đã thống nhất nhé.','Được, nếu có phát sinh ngoài phạm vi mình sẽ báo lại.','Khách muốn biết đầu mối phụ trách và thời gian phản hồi.','Mình sẽ cập nhật tiến độ trên ticket để cả hai bên theo dõi.','Nếu cần bổ sung thông tin đơn hàng thì nhắn mình.','Cảm ơn nhé, mình sẽ ghi rõ kết quả trao đổi.','Ok, giữ trao đổi nội bộ ở đây để tránh trùng liên hệ.','Thống nhất vậy nhé, mình sẽ kiểm tra lại hồ sơ.','Cảm ơn mọi người đã phối hợp.']
 elif topic=='sales':
  l=pick([l for l in leads if l['assignedUserRef'] in sa]); label=l['company']; 
  script=[f'Mình muốn rà soát hồ sơ {label}.',f'Đây là lead {l["ref"]} đúng không?',f'Đúng rồi, khách quan tâm {l["product"].lower()}, số lượng dự kiến {l["quantity"]}.','Cần kiểm tra nhu cầu và người quyết định mua hàng trước.','Mình sẽ đối chiếu thông tin trong hồ sơ.', 'Nhớ xem lịch chăm sóc để không gọi trùng nhé.','Mình cũng muốn rà lại ngân sách trước khi gửi phương án.','Có thể chuẩn bị hai lựa chọn cấu hình cho khách.','Ừ, làm rõ thời gian giao hàng và điều kiện bảo hành nữa.','Các nội dung trao đổi nên lưu lại vào ghi chú.','Nếu khách phản hồi mình sẽ cập nhật trạng thái phù hợp.','Ok, đừng chuyển trạng thái khi chưa đủ thông tin.','Mình sẽ tổng hợp nội dung trước khi gọi lại.','Thống nhất vậy, có thay đổi thì trao đổi tiếp nhé.','Cảm ơn, mình ghi nhận rồi.']
 else:
  t=pick([t for t in tickets if t['supportRef'] in su]); label=t['subject'].split(' – ')[1]; 
  script=[f'Nhờ bạn xem cùng yêu cầu {t["ref"]} của {label}.',f'Mình thấy nội dung là {t["subject"].split(" – ")[0].lower()}.','Cần kiểm tra thông tin khách trước khi phản hồi.','Ừ, mình sẽ xem mô tả và các ghi chú liên quan.','Nhớ đối chiếu mức ưu tiên và thời hạn SLA.','Mình sẽ kiểm tra xem cần phối hợp bên kinh doanh không.','Nếu khách gửi thêm thông tin thì cập nhật ngay vào ticket nhé.','Được, mình sẽ lưu nội dung trao đổi để ca sau nắm được.','Trường hợp cần hẹn lại thì thông báo rõ cho khách.','Mình đồng ý, tránh hứa thời gian khi chưa xác nhận.','Khi đã có kết quả thì ghi cụ thể cách xử lý.','Ừ, chỉ đóng ticket sau khi xác nhận phù hợp.','Có gì vướng thì nhắn trong nhóm nhé.','Ok, mình sẽ theo dõi trên hệ thống.','Cảm ơn bạn.']
 # Make conversations reflect internal exchange, not fabricated changes to records.
 # Use actual case details, varying wording and ensuring messages occur after the referenced record exists.
 variants={
 'handoff':[
 ['Mình gửi thêm thông tin bàn giao cho khách {label} nhé.','Hai bên thống nhất đầu mối cho {label} giúp mình nhé.'],
 ['Được, mình mở hồ sơ {case} để xem luôn.','Mình đã tìm thấy {case}, bạn nói thêm giúp mình.'],
 ['Khách hỏi về {subj}; mình muốn hai bên thống nhất cách phản hồi.','Phần {subj} cần đối chiếu với nội dung bàn giao.'],
 ['Bên khách ai đang phụ trách việc này vậy?','Cho mình xin lại đầu mối khách hàng trong CRM.'],
 ['Bạn xem hồ sơ của {contact} nhé, đó là người liên hệ.','Người liên hệ là {contact}, mình đã lưu trong CRM.'],
 ['Ok, để mình xem các trao đổi trước đó.','Mình sẽ rà ghi chú để tránh hỏi lại khách.'],
 ['Nhờ bạn xem lại điều khoản dịch vụ trước khi phản hồi.','Nhớ kiểm tra phần bàn giao của đơn hàng nhé.'],
 ['Được, nếu thiếu thông tin mình sẽ nhắn lại.','Mình sẽ hỏi bên bạn nếu cần xác nhận thêm.'],
 ['Khách cần biết ai phụ trách yêu cầu này.','Mình nghĩ nên thống nhất đầu mối phản hồi.'],
 ['Mình sẽ lưu nội dung xử lý vào {case}.','Ok, cả hai bên theo dõi tiến độ trên {case} nhé.'],
 ['Cần kiểm tra chứng từ thì cứ báo mình.','Nếu thiếu thông tin từ bên sales thì mình bổ sung.'],
 ['Cảm ơn, mình sẽ ghi chú đầy đủ.','Ừ, mình lưu kết quả trao đổi vào hồ sơ.'],
 ['Thống nhất không liên hệ khách trùng lịch nhé.','Mình giữ một đầu mối để khách dễ theo dõi.'],
 ['Ok, mình sẽ rà lại yêu cầu sau.','Vậy hai bên cứ cập nhật trên CRM nhé.'],
 ['Cảm ơn bạn, phối hợp tiếp nhé.','Rõ rồi, cảm ơn cả nhà.']],
 'sales':[
 ['Bạn có thời gian xem lead {case} của {label} không?','Mình đang xem hồ sơ {label}, trao đổi chút nhé.'],
 ['Ừ, mình mở {case} rồi.','Được, hồ sơ {case} đúng không?'],
 ['Khách quan tâm {product}, khoảng {qty} đơn vị.','Nhu cầu ghi nhận là {qty} đơn vị {product}.'],
 ['Mình cần xác nhận người duyệt ngân sách.','Cần nắm rõ ai phụ trách mua sắm bên khách.'],
 ['Để mình xem lại thông tin hiện có.','Mình sẽ kiểm tra ghi chú trong CRM.'],
 ['Xem lịch hẹn trước khi liên hệ lại nhé.','Nhớ đối chiếu lịch chăm sóc đã đặt.'],
 ['Mình sẽ tính lại phương án theo ngân sách.','Cần rà lại số lượng và giá dự kiến.'],
 ['Có thể đề xuất thêm một phương án phù hợp.','Chuẩn bị lựa chọn khác để khách tham khảo nhé.'],
 ['Nên ghi rõ thời gian giao và bảo hành.','Nhớ làm rõ điều kiện giao hàng nữa.'],
 ['Mình sẽ ghi lại nội dung trao đổi.','Các thay đổi nên lưu trong hồ sơ.'],
 ['Khi có phản hồi thì cập nhật trên CRM.','Mình sẽ cập nhật sau khi xác nhận với khách.'],
 ['Ừ, trạng thái phải đúng tiến độ thực tế.','Nhớ kiểm tra điều kiện trước khi chuyển trạng thái.'],
 ['Mình sẽ tổng hợp lại các câu hỏi cần làm rõ.','Để mình rà soát lần cuối trước khi liên hệ.'],
 ['Ok, thống nhất vậy nhé.','Có thông tin mới thì báo nhau nhé.'],
 ['Cảm ơn bạn.','Rõ rồi, mình ghi lại.']],
 'support':[
 ['Nhờ bạn cùng xem {case} bên {label}.','Có thể rà giúp mình ticket {case} không?'],
 ['Mình thấy yêu cầu liên quan {subj}.','Ừ, nội dung ghi nhận là {subj}.'],
 ['Trước hết xem lại thông tin người liên hệ nhé.','Cần đối chiếu hồ sơ khách trước.'],
 ['Để mình đọc mô tả và lịch sử trao đổi.','Ok, mình sẽ xem các ghi chú đã lưu.'],
 ['Nhớ kiểm tra hạn SLA theo mức ưu tiên.','Cần xem hạn xử lý trong ticket nữa.'],
 ['Mình sẽ xem có cần hỏi thêm bộ phận sales không.','Nếu cần phối hợp sales mình sẽ báo.'],
 ['Thông tin mới thì cập nhật trong {case} nhé.','Nếu khách bổ sung mô tả, lưu ngay trên CRM.'],
 ['Ừ, để người xử lý tiếp nắm được.','Mình sẽ ghi đủ để tiện bàn giao ca.'],
 ['Nếu phải hẹn khách thì xác nhận khung giờ rõ ràng.','Trường hợp cần thêm thời gian, nhớ phản hồi khách.'],
 ['Đúng, chưa chắc thời gian thì không cam kết.','Mình sẽ thống nhất thời điểm phản hồi trước.'],
 ['Kết quả xử lý cần ghi cụ thể.','Nhớ lưu hướng dẫn hoặc phương án đã thực hiện.'],
 ['Chỉ đóng khi đã xác nhận với khách nhé.','Mình sẽ kiểm tra điều kiện đóng yêu cầu.'],
 ['Có phát sinh thì trao đổi thêm ở đây.','Nếu vướng nghiệp vụ thì nhắn lại nhé.'],
 ['Ok, mình theo dõi ticket này.','Được, mình rà lại hồ sơ sau.'],
 ['Cảm ơn nhé.','Rõ rồi.']]
 }
 context=({'label':label,'case':l['ref'],'product':l['product'].lower(),'qty':l['quantity']} if topic=='sales' else {'label':label,'case':t['ref'],'subj':t['subject'].split(' – ')[0].lower(),'contact':customers[int(t['customerRef'].split('-')[1])-1]['fullName']})
 for j,choices in enumerate(variants[topic]):
  if R.random()<0.78: script[j]=pick(choices).format(**context)
 relevant=l if topic=='sales' else t
 start=max(anchor-dt.timedelta(days=R.randint(0,6),hours=R.randint(3,8)),dt.datetime.fromisoformat(relevant['createdAt'])+dt.timedelta(minutes=5)); start=min(start,anchor-dt.timedelta(minutes=50)); n=15 if i<=10 else 14; created=start-dt.timedelta(minutes=5); participants=[]
 for j,m in enumerate(members): participants.append(dict(userRef=m,role=('OWNER' if j==0 else 'MEMBER') if kind=='GROUP' else 'MEMBER',status='ACTIVE',readThroughMessageRef=None))
 conversations.append(dict(ref=ref,organizationRef='ORG-001',type=kind,name=name,creatorRef=members[0],participants=participants,createdAt=iso(created),topic=label))
 for j in range(n):
  speaker=[actor1,actor2][j%2] if kind=='DIRECT' else ([actor1,actor2]+[m for m in members if m not in [actor1,actor2]])[j%len(members)]; msgref=key('MSG',len(messages)+1); messages.append(dict(ref=msgref,conversationRef=ref,senderRef=speaker,type='TEXT',content=script[j],createdAt=iso(start+dt.timedelta(minutes=j*3)),clientMessageId=f'demo-{msgref.lower()}'))
 for j,p in enumerate(participants): p['readThroughMessageRef']=messages[-1-(0 if j%3==0 else min(2+j%4,n-1))]['ref']
# Verify counts, relations and time invariants. Data contract is not actual DB schema.
data=dict(metadata=dict(dataset='STAPlus Demo Dataset',version='1.0',synthetic=True,referenceTime=iso(anchor),timezone='Asia/Ho_Chi_Minh',currency='VND',phoneNote='Số điện thoại giả lập; không gọi, gửi SMS hay email ra ngoài.',schemaNote='Logical references only; map enum, fields, ids and business rules to current source before seeding.'),organizations=[dict(ref='ORG-001',name='Công ty Thương mại CRM',industry='Thương mại thiết bị văn phòng và công nghệ',size='21 nhân viên',timezone='Asia/Ho_Chi_Minh',currency='VND')],users=users,leads=leads,customers=customers,customerActivities=activities,deals=deals,tickets=tickets,followUps=followups,notifications=notifications,conversations=conversations,messages=messages)
expected=dict(organizations=1,users=21,leads=200,customers=100,customerActivities=300,deals=80,tickets=100,followUps=60,notifications=100,conversations=35,messages=500)
assert all(len(data[k])==v for k,v in expected.items())
allrefs={x['ref']:x for k in expected for x in data[k]}; assert len(allrefs)==sum(expected.values())
for k in expected:
 for x in data[k]:
  for f,v in x.items():
   if f.endswith('Ref') and v is not None: assert v in allrefs,(k,x['ref'],f,v)
  if 'updatedAt' in x: assert x['createdAt']<=x['updatedAt']<=iso(anchor)
for c in customers:
 l=allrefs[c['leadRef']]; assert l['status']=='CONVERTED' and l['email']==c['email'] and l['assignedUserRef']==c['assignedUserRef']
for t in tickets:
 d=allrefs[t['dealRef']]; assert d['stage']=='WON' and d['customerRef']==t['customerRef'] and d['closedAt']<=t['createdAt']; assert U[t['supportRef']]['role']=='SUPPORT'
for f in followups:
 assert allrefs[f['targetRef']]['createdAt']<=f['createdAt']<=f['dueAt']; assert (f['dueAt']>iso(anchor))==(f['demoTiming']=='UPCOMING'); assert f['status']=='COMPLETED' if f['demoTiming']=='COMPLETED' else f['status']=='PENDING'
for c in conversations:
 cm=[m for m in messages if m['conversationRef']==c['ref']]; members={p['userRef'] for p in c['participants']}; assert all(m['senderRef'] in members and c['createdAt']<=m['createdAt']<=iso(anchor) for m in cm); assert all(allrefs[p['readThroughMessageRef']]['conversationRef']==c['ref'] for p in c['participants'])
assert len({tuple(sorted(p)) for p in pairs})==30
summary=dict(counts=expected,leadStatus=dict(collections.Counter(l['status'] for l in leads)),leadSource=dict(collections.Counter(l['source'] for l in leads)),dealStage=dict(collections.Counter(d['stage'] for d in deals)),wonRevenueVnd=sum(d['amount'] for d in won),ticketStatus=dict(collections.Counter(t['status'] for t in tickets)),ticketPriority=dict(collections.Counter(t['priority'] for t in tickets)),followUpTiming=dict(collections.Counter(f['demoTiming'] for f in followups)),notificationRead=dict(collections.Counter('READ' if n['read'] else 'UNREAD' for n in notifications)),conversationType=dict(collections.Counter(c['type'] for c in conversations)),validation='PASS: counts, unique references, reference integrity, selected chronology and chat membership; not backend integration tests')
(root/'demo_data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); (root/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(summary,ensure_ascii=False,indent=2))
