"""Commercial release regression checks on disposable databases."""
from datetime import date, timedelta
import unittest
import test_housing as helpers
from inventory import today

PID=helpers.PID


class Market(unittest.TestCase):
    setUp=helpers.Accommodation.setUp
    actor=helpers.Accommodation.actor
    post=helpers.Accommodation.post
    scalar=helpers.Accommodation.scalar
    add=helpers.Accommodation.add
    room=helpers.Accommodation.room

    def two_rooms(self, **changes):
        self.add(rent=7000, deposit=20000, fees=0)
        self.post(self.owner,helpers.ROOMS,**self.room(number='B',rent=8000,deposit=4000,fees=0,
            **changes))
        return self.scalar('select max(id) from rooms where pg=?',PID)

    def results(self, query):
        html=self.client.get('/explore?bookable=1&'+query).text
        return html.split('<div class="grid">')[-1]

    def test_move_in_sort_uses_actual_lowest_total(self):
        b=self.two_rooms()
        cards=self.results("sort=initial")
        self.assertIn("₹8,000",cards)
        self.assertIn("₹12,000",cards)
        self.assertNotIn("₹7,000",cards)
        self.assertIn(f"unit={b}",cards)
        self.assertIn("₹7,000",self.results("sort=price"))
        self.assertIn("₹8,000",self.results("sort=price_desc"))
        self.assertIn("₹7,000",self.results("sort=initial&rent=7500"))

    def test_comparison_auto_price_and_room_pin(self):
        b=self.two_rooms()
        self.post(self.client,"/compare",pg=PID)
        self.post(self.client,"/compare",pg=helpers.OTHER)
        self.assertIn("₹12,000",self.client.get('/compare').text)
        self.post(self.client,"/compare",pg=PID,unit=self.rid,action='offer')
        self.post(self.client,"/compare",action="preference",priority="trust")
        self.assertIn("₹27,000",self.client.get('/compare').text)
        self.post(self.client,"/compare",pg=PID,unit=b,action='offer')
        self.assertIn("₹12,000",self.client.get('/compare').text)

    def test_future_beds_and_facilities_do_not_mix(self):
        tomorrow=(date.fromisoformat(today())+timedelta(days=1)).isoformat()
        self.two_rooms(available_from=tomorrow,capacity=1,facility=['Meals'])
        self.assertIn("₹8,000",self.results("sort=initial&move_in="+today()))
        self.assertIn(tomorrow,self.results("sort=initial"))
        self.assertIn("₹7,000",self.results("sort=price&move_in="+today()))
        self.assertNotIn("₹8,000",self.results("sort=initial&facility=Gym"))
        self.assertIn("₹8,000",self.results("sort=initial&sharing=Single&facility=Meals&move_in="+tomorrow))

    def test_filtered_comparison_rejects_other_room_and_reset_requotes(self):
        b=self.two_rooms()
        self.results('rent=7500')
        self.post(self.client,"/compare",pg=PID,filtered=1,automatic=1,unit=self.rid)
        self.assertIn("₹27,000",self.client.get('/compare').text)
        self.post(self.client,"/compare",409,pg=PID,unit=b,action='offer')
        self.post(self.client,"/compare",pg=PID,action='reset-room')
        self.assertIn("₹12,000",self.client.get('/compare').text)

    def test_inconsistent_refund_rejected(self):
        self.add()
        self.db.execute("insert into verifications(pg,student,note,evidence,status) values(?,1,'Verified','','approved')",(PID,))
        self.db.commit()
        for stay,refund in [('previously','Still resident'),('currently','Denied')]:
            self.post(self.student,f"/pg/{PID}/review",400,body="Quiet room",experience="Receipt",
                      amount=5000,residency_status=stay,refund=refund,overall=4,cleanliness=4,management=4,
                      taste=4,hygiene=4,variety=4,meal_quality=4,security=4,cctv=4,neighborhood=4,curfew=4)
        self.assertEqual(self.scalar("select count(*) from reviews where student=1 and pg=?",PID),0)

    def test_fractional_ratings_and_past_residency(self):
        page=self.client.get(f"/pg/{PID}").text
        self.assertIn('aria-label="4.5 out of 5"',page)
        self.assertIn('width="50%"',page)
        self.assertNotIn('>1 stars<',page)
        self.assertNotIn("Previous stay",page.split('id="review-list"')[-1].split('id="trust-score"')[0])
