import pandas as pd
from bokeh.io import output_file
from bokeh.layouts import column
from bokeh.models import (
    ColumnDataSource,
    CustomJS,
    HoverTool,
    Div,
    Select,
)
from bokeh.plotting import figure, show

BASE_URL = ('https://raw.githubusercontent.com/MainakRepositor/Datasets/master/F1/')
START_DRIVER = 'Lewis Hamilton'
TOP_N = 10

#Step 1: Load data
#Load data
drivers_df = pd.read_csv(BASE_URL + 'drivers.csv', encoding = 'latin-1')
races_df = pd.read_csv(BASE_URL + 'races.csv')
standings_df = pd.read_csv(BASE_URL + 'driverStandings.csv')
laps_df = pd.read_csv(BASE_URL + 'lapTimes.csv')
results_df = pd.read_csv(BASE_URL + 'results.csv')
status_df = pd.read_csv(BASE_URL + 'status.csv')

race_year = races_df.set_index('raceId')['year']
laps_df['year'] = laps_df['raceId'].map(race_year)

#Step 2: build main dataframe
data = pd.DataFrame()
data['driverId'] = drivers_df['driverId'] #used to match each driver to the other tables
data['Driver'] = drivers_df['forename'] + ' ' + drivers_df['surname'] #Drivers name
data = data.drop_duplicates(subset = ['Driver']) #one driver per name

standings_df['year'] = standings_df['raceId'].map(race_year)
last_race = standings_df.groupby('year')['raceId'].max() #gets last race
final_standings = standings_df[standings_df['raceId'].isin(last_race)][['driverId', 'year', 'position', 'wins']]
final_standings = final_standings.rename(columns = {'position': 'Standing', 'wins': 'Wins'})
data = data.merge(final_standings, on = 'driverId', how = 'inner') #add last race and number of wins for driver

race_median = laps_df.groupby('raceId')['milliseconds'].transform('median')
clean_laps = laps_df[laps_df['milliseconds'] < race_median * 2]
lap_avg = clean_laps.groupby(['driverId', 'year'])['milliseconds'].mean().reset_index() #drop outliers
lap_avg['LapTime'] = lap_avg['milliseconds'] / 1000 #milliseconds -> seconds
field_lap = clean_laps.groupby('year')['milliseconds'].mean() / 1000 #avg of all drivers per season in seconds
data = data.merge(lap_avg[['driverId', 'year', 'LapTime']], on = ['driverId', 'year'], how = 'left') #lap time

#gets average of races rinished per driver (for cleaning up data from results_df as text and different phrases are used for the data)
results_df['year'] = results_df['raceId'].map(race_year)
results_df['status'] = results_df['statusId'].map(status_df.set_index('statusId')['status'])
starts_df = results_df[~results_df['status'].isin(['Did not qualify', 'Did not prequalify', 'Withdrew'])].copy()
starts_df['Finished'] = starts_df['status'].str.match(r'Finished|\+\d+ Laps?')
field_finish = starts_df.groupby('year')['Finished'].mean() * 100
finish_season = starts_df.groupby(['driverId', 'year'])['Finished'].agg(Finished = 'sum', Starts = 'count').reset_index()
data = data.merge(finish_season, on = ['driverId', 'year'], how = 'left')
data['FinishRate'] = data['Finished'] / data['Starts'] * 100 #% of the driver's race starts they finished

#Step 4 top 10 drivers by best average championship finish over their career
years = f'{data["year"].min()}-{data["year"].max()}'
lap_years = f'{laps_df["year"].min()}-{laps_df["year"].max()}'
career_df = data.groupby('Driver').agg(
    avg_pos = ('Standing', 'mean'), 
    avg_lap = ('LapTime', 'mean'), 
    wins = ('Wins', 'sum'),
    seasons = ('year', 'count'),
)
career_df = career_df.dropna(subset = ['avg_lap']).nsmallest(TOP_N, 'avg_pos').reset_index()

#Step 5 reshape data for the interactive page
wide_df = data.pivot(index = 'year', columns = 'Driver')
rank_by_year = wide_df['Standing']
lap_by_year = wide_df['LapTime']
finished_by_year = wide_df['Finished']
starts_by_year = wide_df['Starts']
rate_by_year = wide_df['FinishRate']
has_both = rank_by_year.notna().any() & lap_by_year.notna().any()
driver_list = sorted(rank_by_year.columns[has_both])
rank_all = ColumnDataSource(rank_by_year)
lap_all = ColumnDataSource(lap_by_year)
rate_all = ColumnDataSource(rate_by_year)
finished_all = ColumnDataSource(finished_by_year)
starts_all = ColumnDataSource(starts_by_year)
rank_source = ColumnDataSource(data = {
    'year': rank_by_year.index,
    'Position': rank_by_year[START_DRIVER]
})
lap_source = ColumnDataSource(data = {
    'year': lap_by_year.index,
    'LapTime': lap_by_year[START_DRIVER],
    'Field': field_lap.reindex(lap_by_year.index)
})
finish_source = ColumnDataSource(data = {
    'year': rate_by_year.index,
    'Rate': rate_by_year[START_DRIVER],
    'Finished': finished_by_year[START_DRIVER],
    'Starts': starts_by_year[START_DRIVER],
    'Field': field_finish.reindex(rate_by_year.index)
})

#Step 6 axis limits for each driver
#adjustable x axis for drivers who have short careers and drivers who have long careers
career_years = data.groupby('Driver')['year'].agg(['min', 'max'])
x_limits = {d: [int(r['min']) - 0.5, int(r['max']) + 0.5] for d, r in career_years.iterrows()}
rank_limits = (rank_by_year.max() + 1).to_dict()
lap_limits = {}
for d in driver_list:
    laps = lap_by_year[d].dropna()
    both = pd.concat([laps, field_lap[laps.index]])
    lap_limits[d] = [float(both.min() - 2), float(both.max() + 2)]

#Step 7 build the charts
#chart 1: placement of driver at the end of season
rank_plot = figure(
    x_range = x_limits[START_DRIVER],
    #flipped so 1st place is at the top
    y_range = (rank_limits[START_DRIVER], 0.5),
    title = f'{START_DRIVER}: Championship Finish by Season',
    x_axis_label = 'Season',
    y_axis_label = 'Championship Position',
    width = 800,
    height = 400,
    tools = 'pan, wheel_zoom, box_zoom, reset, save'
)
rank_plot.line(x = 'year', y = 'Position', source = rank_source, line_width = 2)
rank_plot.scatter(x = 'year', y = 'Position', source = rank_source, size = 8)
rank_plot.add_tools(HoverTool(tooltips = [
    ('Season', '@year'),
    ('Position', '@Position')
]))

#chart 2: average lap time by season vs. all drivers
lap_plot = figure(
    #shares the season axis with the ranking chart
    x_range = rank_plot.x_range,
    y_range = lap_limits[START_DRIVER],
    title = f'{START_DRIVER}: Average Lap Time by Season',
    x_axis_label = 'Season',
    y_axis_label = 'Average Lap Time (s)',
    width = 800,
    height = 400,
    tools = 'pan, wheel_zoom, box_zoom, reset, save'
)
lap_plot.line(x = 'year', y = 'Field', source = lap_source, line_dash = 'dashed', line_width = 2, color = 'red', legend_label = 'All drivers')
lap_plot.line(x = 'year', y = 'LapTime', source = lap_source, line_width = 2, legend_label = 'Selected driver')
lap_plot.scatter(x = 'year', y = 'LapTime', source = lap_source, size = 8)
lap_plot.add_tools(HoverTool(tooltips = [
    ('Season', '@year'),
    ('Average Lap', '@LapTime{0.00} s'),
    ('All Drivers', '@Field{0.00} s')
]))
lap_plot.legend.location = 'top_left'

#chart 3: races finished by season vs. all drivers
finish_plot = figure(
    #shares the season axis with the other two charts
    x_range = rank_plot.x_range,
    y_range = (0, 105),
    title = f'{START_DRIVER}: Races Finished by Season',
    x_axis_label = 'Season',
    y_axis_label = 'Races Finished (%)',
    width = 800,
    height = 400,
    tools = 'pan, wheel_zoom, box_zoom, reset, save'
)
finish_plot.line(x = 'year', y = 'Field', source = finish_source, line_dash = 'dashed', line_width = 2, color = 'red', legend_label = 'All drivers')
finish_plot.line(x = 'year', y = 'Rate', source = finish_source, line_width = 2, legend_label = 'Selected driver')
finish_plot.scatter(x = 'year', y = 'Rate', source = finish_source, size = 8)
finish_plot.add_tools(HoverTool(tooltips = [
    ('Season', '@year'),
    ('Finished', '@Finished{0} of @Starts{0} races (@Rate{0}%)'),
    ('All Drivers', '@Field{0.0}%')
]))
finish_plot.legend.location = 'bottom_left'

#Step 8 driver dropdown: swaps the selected driver's data into all three charts in the browser
driver_select = Select(
    title = f'Driver (drivers who raced {lap_years})',
    value = START_DRIVER,
    options = driver_list,
    width = 800
)
driver_select.js_on_change(
    'value',
    CustomJS(
        args = dict(
            rank_source = rank_source,
            lap_source = lap_source,
            rank_all = rank_all,
            lap_all = lap_all,
            rank_plot = rank_plot,
            lap_plot = lap_plot,
            x_limits = x_limits,
            rank_limits = rank_limits,
            lap_limits = lap_limits,
            finish_source = finish_source,
            rate_all = rate_all,
            finished_all = finished_all,
            starts_all = starts_all,
            finish_plot = finish_plot
        ),
        code = """
            const driver = cb_obj.value;
            rank_source.data = {...rank_source.data, Position: rank_all.data[driver]};
            lap_source.data = {...lap_source.data, LapTime: lap_all.data[driver]};
            finish_source.data = {
                ...finish_source.data,
                Rate: rate_all.data[driver],
                Finished: finished_all.data[driver],
                Starts: starts_all.data[driver]
            };
            rank_plot.x_range.start = x_limits[driver][0];
            rank_plot.x_range.end = x_limits[driver][1];
            rank_plot.y_range.start = rank_limits[driver];
            rank_plot.y_range.end = 0.5;
            rank_plot.title.text = driver + ': Championship Finish by Season';
            lap_plot.y_range.start = lap_limits[driver][0];
            lap_plot.y_range.end = lap_limits[driver][1];
            lap_plot.title.text = driver + ': Average Lap Time by Season';
            finish_plot.title.text = driver + ': Races Finished by Season';
        """,
    ),
)

#Step 9 page title, layout, save the HTML page and open it
layout = column(driver_select, rank_plot, lap_plot, finish_plot)
output_file('f1_driver_charts.html', title = 'How Formula 1 Has Changed')
show(layout)

#Step 10 print the top drivers table in the terminal
print(f'Top {TOP_N} Drivers by Average Championship Finish, {years}:')
print(career_df[['Driver', 'avg_lap', 'wins', 'seasons']].round(2).to_string(index = False))
