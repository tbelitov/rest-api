from fastapi import FastAPI, Depends #database check
import enum
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Enum, func #create engine connects to a database
from sqlalchemy.ext.declarative import declarative_base #base class for sqlalchemy
from sqlalchemy.orm import sessionmaker, Session #inside sql queries; session check
from apscheduler.schedulers.background import BackgroundScheduler
import requests #http requests
from datetime import datetime

app = FastAPI()

database_url = "sqlite:///./database.db"
engine = create_engine(database_url, connect_args = {"check_same_thread": False})
session_local = sessionmaker(bind = engine) #sessions (connections) to the db
base = declarative_base() #.metadata to create tables automatically

background_interval = 60

class state_population(base): #sqlalchemy model
    __tablename__ = "state_population"
    id = Column(Integer, primary_key = True, index = True) #index - internal searching requirement for optimization
    state_name = Column(String, unique = True, index = True)
    population = Column(Integer)
    last_updated = Column(DateTime)

class error_enum(enum.Enum):
    FETCH = "Data fetching failed."
    PROCESS = "Data processing failed."
    HTTP = "HTTP request failed."

class log(base):
    __tablename__ = "log"
    id = Column(Integer, primary_key = True, index = True)
    error_type = Column(Enum(error_enum), nullable = False)
    message = Column(String, nullable = True)
    logged = Column(DateTime)

base.metadata.create_all(bind = engine) #build tables

def bridge_db():
    db = session_local() #connect
    try:
        yield db #hand db pointer and pause
    finally: #endline
        db.close() #disconnect

def data_fetch():
    
    all_features = [] #full features list (2000+)

    record_count = 2000
    offset = 0

    url = "https://services.arcgis.com/P3ePLMYs2RVChkJx/ArcGIS/rest/services/USA_Census_Counties/FeatureServer/0/query"
    while True:
        parameters = {
            "where": "1=1",
            "outFields": "STATE_NAME, POPULATION",
            "f": "json",
            "resultRecordCount": record_count,
            "resultOffset": offset,
        }

        try:
            response = requests.get(url, params=parameters) #GET to the url, params = {parameter list}
            response.raise_for_status() #200(ok) - keeps on; error code - raises httperror, caught by except
            data = response.json() #converter
        except Exception: #catches error object
            db = session_local()
            error_row = log(
                error_type = error_enum.FETCH,
                logged = datetime.now()
            )
            db.add(error_row)
            db.commit()
            db.close()
            break
            

        features = data.get("features", []) #current batch; if something goes wrong - [] (anti crash)
        all_features.extend(features) #record in all_features

        if len(features) < record_count:
            break

        offset += record_count

    return all_features

def data_process(features):

    state_population_struct = {} #c++ struct equivalent, as struct members are json attributes

    for feature in features:
        attribute_struct = feature.get("attributes", {}) #gets attributes in a struct

        s = attribute_struct.get("STATE_NAME") #one value
        p = attribute_struct.get("POPULATION") or 0 #one value; missing = 0

        if s:
            state_population_struct[s] = state_population_struct.get(s, 0) + p # s += p (with the ability of s to be null); basically grouping

    db = session_local() #database connection

    try:
        for s, p in state_population_struct.items(): #.items fetches the state name and the population
            row = db.query(state_population).filter_by(state_name=s).first()
            #this unholy line converted to a sql query looks like:
            #SELECT * FROM state_population WHERE state_name = *s value* LIMIT 1;
            if row: #already existing row gets values update
                row.population = p
                row.last_updated = datetime.now()
            else: #creating a new row
                row = state_population(
                    state_name=s,
                    population=p,
                    last_updated=datetime.now()
                )
                db.add(row)
        db.commit() #sql commit
    except Exception:
        db.rollback() #sql rollback
        error_row = log(
            error_type = error_enum.PROCESS,
            logged = datetime.now()
        )
        db.add(error_row)
        db.commit()

    db.close() #turn off session, disconnect database

def background_job():
    data = data_fetch()
    if data:
        data_process(data)

scheduler = BackgroundScheduler()
scheduler.add_job(
    background_job, #without () it passes the function; if it was bg_job() itll do the function then pass the return value
    trigger = "interval", #just a trigger type
    minutes = background_interval
)
background_job()
scheduler.start()

@app.get("/states") #http GET /states
def get_all_states(db: Session = Depends(bridge_db)):
    try:
        rows = db.query(state_population).all() #equivalent of
        #SELECT * FROM state_population;
        return [
            {
                "state_name": row.state_name,
                "population": row.population,
                "last_updated": row.last_updated
            }
            for row in rows #returns it as a list of dictionaries (json)
        ]
    except Exception:
        log_db = session_local() #new session because its already returned in the TRY block
        error_row = log(
            error_type = error_enum.HTTP,
            message = f"500: Internal server error.",
            logged = datetime.now()
        )
        log_db.add(error_row)
        log_db.commit()
        log_db.close()
        return {"error": "500: Internal server error."}

@app.get("/states/{state_name}") #http GET /states/{state name} - search engine
def get_state(state_name: str, db: Session = Depends(bridge_db)):
    row = db.query(state_population).filter(func.lower(state_population.state_name) == state_name.lower()).first()
    #SELECT * FROM state_population WHERE state_name = *s value* LIMIT 1; (now upgraded for lowercase)

    if row is None:
        error_row = log(
            error_type = error_enum.HTTP,
            message = f"404: Not found: {state_name} does not exist.",
            logged = datetime.now()
        )
        db.add(error_row)
        db.commit()
        return {"error": f"404: Not found: {state_name} does not exist."}

    return {
        "state_name": row.state_name,
        "population": row.population,
        "last_updated": row.last_updated
    }
