from django.core.management.base import BaseCommand
from plots.models import Plot, Project

PLOT_COORDS = {
    '1':  '324,912,280,799,453,799,453,890',
    '2':  '248,711,456,712,456,801,285,800',
    '3':  '341,709,340,609,213,611,248,709',
    '4':  '338,608,416,611,416,709,339,709',
    '5':  '413,610,491,610,492,708,415,709',
    '6':  '492,607,565,610,565,708,492,708',
    '7':  '450,709,565,708,566,764,456,764',
    '8':  '565,821,566,764,451,764,453,825',
    '9':  '454,887,454,820,565,820,565,870',
    '10': '621,859,621,775,732,775,732,839',
    '11': '621,709,733,709,732,778,620,776',
    '12': '617,607,692,609,695,711,620,710',
    '13': '691,608,771,605,768,709,692,710',
    '14': '768,608,845,608,845,709,769,710',
    '15': '730,710,842,708,845,780,730,778',
    '16': '729,841,732,779,845,776,845,825',
    '17': '912,823,912,776,1025,774,1025,818',
    '18': '911,711,1022,711,1025,778,912,780',
    '19': '914,608,985,607,985,708,911,712',
    '20': '985,610,1060,605,1061,711,984,711',
    '21': '1064,610,1141,606,1137,711,1064,710',
    '22': '1026,776,1025,711,1139,712,1137,776',
    '23': '1023,816,1023,775,1141,776,1139,831',
    '24': '1193,843,1193,775,1295,779,1282,859',
    '25': '1193,775,1190,708,1301,709,1294,776',
    '26': '1226,607,1309,607,1299,708,1231,708',
    '27': '1249,532,1249,429,1323,436,1316,532',
    '28': '1183,422,1249,427,1249,537,1182,534',
    '29': '1114,414,1179,423,1182,531,1117,531',
    '30': '1044,406,1111,413,1111,535,1046,532',
    '31': '976,404,1043,407,1047,533,983,535',
    '32': '980,532,911,532,914,400,974,402',
    '33': '775,398,848,398,844,531,778,533',
    '34': '712,401,778,400,775,532,711,533',
    '35': '642,400,709,402,709,532,643,535',
    '36': '577,407,643,400,643,532,573,535',
    '37': '507,408,575,407,575,533,509,532',
    '38': '442,412,509,409,509,535,439,531',
    '39': '373,418,440,409,437,531,373,533',
    '40': '303,420,371,418,373,531,304,535',
    '41': '251,427,301,425,303,534,249,534',
    '42': '132,433,247,425,249,481,154,481',
    '43': '150,480,248,480,249,530,174,536',
}


def coords_to_bbox(coord_str):
    """Convert polygon coords string to bounding box x,y,w,h"""
    points = [int(v) for v in coord_str.split(',')]
    xs = points[0::2]
    ys = points[1::2]
    x = min(xs)
    y = min(ys)
    w = max(xs) - x
    h = max(ys) - y
    return x, y, w, h


def coords_to_svg_points(coord_str):
    """Convert polygon coords string to SVG points format"""
    points = [int(v) for v in coord_str.split(',')]
    pairs = []
    for i in range(0, len(points), 2):
        pairs.append(f"{points[i]},{points[i+1]}")
    return ' '.join(pairs)


class Command(BaseCommand):
    help = 'Import new coordinates for ZOHRA FATHIMA NAGAR plots (clears old coords first)'

    def handle(self, *args, **kwargs):
        try:
            project = Project.objects.get(name__icontains='ZOHRA FATHIMA')
        except Project.DoesNotExist:
            self.stdout.write(self.style.ERROR('Project "ZOHRA FATHIMA NAGAR" not found!'))
            return

        # Step 1: Clear all old coordinates
        cleared = project.plots.all().update(
            map_x=0, map_y=0, map_width=0, map_height=0, map_shape=''
        )
        self.stdout.write(self.style.WARNING(f'Cleared old coords for {cleared} plots'))

        # Step 2: Import new coordinates
        updated = 0
        skipped = []

        for plot_num, coord_str in PLOT_COORDS.items():
            try:
                plot = Plot.objects.get(project=project, plot_number=plot_num)
                x, y, w, h = coords_to_bbox(coord_str)
                svg_points = coords_to_svg_points(coord_str)
                plot.map_x = x
                plot.map_y = y
                plot.map_width = w
                plot.map_height = h
                plot.map_shape = svg_points
                plot.save()
                updated += 1
                self.stdout.write(f'  ✓ Plot {plot_num} → x:{x} y:{y} w:{w} h:{h}')
            except Plot.DoesNotExist:
                skipped.append(plot_num)

        self.stdout.write(self.style.SUCCESS(f'\n✅ Updated: {updated} plots'))
        if skipped:
            self.stdout.write(self.style.WARNING(f'⚠ Skipped (not in DB): {", ".join(skipped)}'))