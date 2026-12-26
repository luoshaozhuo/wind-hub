85:    if compiled:
97:                WHERE d.farm_id=c.farm_id AND d."group"=t.device_group
110:                   WHERE d.farm_id=s.farm_id AND d."group"=t.device_group
143:            if compiled
147:            WHERE t.delivery_mode<>c.delivery_mode LIMIT 1
196:        if graph and 'd."group"=t.device_group' in sql:
198:                'd."group"', "d.device_group"
206:           WHERE (t.delivery_mode='reliable' AND s.target_type<>'kafka')
207:              OR (t.delivery_mode='realtime' AND s.target_type='kafka')
